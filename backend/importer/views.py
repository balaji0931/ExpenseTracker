from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from django.contrib.auth import get_user_model
from django.db import transaction
from rest_framework import status
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from expenses.models import Expense, ExpenseShare, Settlement
from groups.models import Group, GroupMembership
from .anomaly_detector import detect_anomalies
from .models import ImportAnomaly, ImportReport
from .parser import parse_csv
from .serializers import ImportReportSerializer

User = get_user_model()

# Core members who get regular accounts
CORE_MEMBERS = {'Aisha', 'Rohan', 'Priya', 'Meera', 'Dev', 'Sam'}

# Default USD -> INR exchange rate
USD_EXCHANGE_RATE = Decimal('85.0')


# In-memory caches for import performance
_user_cache = {}
_membership_cache = set()


def _get_or_create_user(name):
    """Get or create a user by display name. Returns (user, created)."""
    if not name:
        return None, False

    # Clean special names like "Dev's Friend Kabir" -> "Kabir"
    clean_name = name
    is_guest = name not in CORE_MEMBERS
    if "'S " in name.upper() or "'s " in name:
        # Extract last word as actual name
        parts = name.split()
        clean_name = parts[-1] if parts else name
        is_guest = True

    username = clean_name.lower().replace(' ', '_').replace("'", '')

    # Check cache first
    if username in _user_cache:
        return _user_cache[username], False

    try:
        user = User.objects.get(username=username)
        _user_cache[username] = user
        return user, False
    except User.DoesNotExist:
        user = User.objects.create_user(
            username=username,
            password='password123',
            is_guest=is_guest,
        )
        _user_cache[username] = user
        return user, True


def _ensure_membership(group, user, expense_date):
    """Ensure user has a membership in the group covering the expense date."""
    if not user or not expense_date:
        return

    cache_key = (group.id, user.id)
    if cache_key in _membership_cache:
        return

    existing = GroupMembership.objects.filter(
        group=group, user=user
    ).order_by('joined_at').first()
    if existing:
        if existing.joined_at > expense_date:
            existing.joined_at = expense_date
            existing.save()
    else:
        GroupMembership.objects.create(
            group=group, user=user, joined_at=expense_date
        )
    _membership_cache.add(cache_key)


def _calculate_shares(row, amount_inr, participant_users):
    """Calculate expense shares based on split type."""
    split_type = row['split_type'] or 'equal'
    split_details = row.get('split_details', {})
    shares = []

    if split_type == 'equal' or not split_details:
        if not participant_users:
            return []
        per_person = (amount_inr / len(participant_users)).quantize(
            Decimal('0.01'), rounding=ROUND_HALF_UP
        )
        for user in participant_users:
            shares.append({
                'user': user,
                'share_value': Decimal('1'),
                'amount_owed': per_person,
            })
    elif split_type == 'percentage':
        for user in participant_users:
            username_title = user.username.title()
            pct = split_details.get(username_title, Decimal('0'))
            if pct == Decimal('0'):
                # Try matching by first name
                for detail_name, detail_val in split_details.items():
                    if detail_name.lower() == user.username.lower():
                        pct = detail_val
                        break
            owed = (amount_inr * pct / Decimal('100')).quantize(
                Decimal('0.01'), rounding=ROUND_HALF_UP
            )
            shares.append({
                'user': user,
                'share_value': pct,
                'amount_owed': owed,
            })
    elif split_type == 'unequal':
        for user in participant_users:
            username_title = user.username.title()
            val = split_details.get(username_title, Decimal('0'))
            if val == Decimal('0'):
                for detail_name, detail_val in split_details.items():
                    if detail_name.lower() == user.username.lower():
                        val = detail_val
                        break
            shares.append({
                'user': user,
                'share_value': val,
                'amount_owed': val.quantize(
                    Decimal('0.01'), rounding=ROUND_HALF_UP
                ),
            })
    elif split_type == 'share':
        total_shares = sum(split_details.values()) if split_details else Decimal('0')
        for user in participant_users:
            username_title = user.username.title()
            sv = split_details.get(username_title, Decimal('0'))
            if sv == Decimal('0'):
                for detail_name, detail_val in split_details.items():
                    if detail_name.lower() == user.username.lower():
                        sv = detail_val
                        break
            if total_shares > 0:
                owed = (amount_inr * sv / total_shares).quantize(
                    Decimal('0.01'), rounding=ROUND_HALF_UP
                )
            else:
                owed = Decimal('0.00')
            shares.append({
                'user': user,
                'share_value': sv,
                'amount_owed': owed,
            })

    return shares


class ImportCSVView(APIView):
    permission_classes = [AllowAny]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request, group_id):
        # Validate group
        try:
            group = Group.objects.get(pk=group_id)
        except Group.DoesNotExist:
            return Response(
                {'error': 'Group not found.'},
                status=status.HTTP_404_NOT_FOUND,
            )

        # Get uploaded file
        csv_file = request.FILES.get('file')
        if not csv_file:
            return Response(
                {'error': 'No file uploaded. Send a CSV file as "file".'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        file_content = csv_file.read().decode('utf-8-sig')

        # Parse CSV
        parsed_rows, all_anomalies = parse_csv(file_content)

        # Run anomaly detection
        parsed_rows, all_anomalies = detect_anomalies(
            parsed_rows, all_anomalies
        )
        # Determine the importing user
        if request.user.is_authenticated:
            importing_user = request.user
        else:
            importing_user, _ = _get_or_create_user('Aisha')

        # Wrap all DB writes in a single transaction for performance
        # (avoids hundreds of individual round-trips to remote Neon DB)
        return self._process_import(
            group, importing_user, csv_file, parsed_rows, all_anomalies
        )

    @transaction.atomic
    def _process_import(self, group, importing_user, csv_file, parsed_rows, all_anomalies):
        # Clear caches for fresh import
        global _user_cache, _membership_cache
        _user_cache = {}
        _membership_cache = set()

        # Create import report
        report = ImportReport.objects.create(
            group=group,
            imported_by=importing_user,
            total_rows=len(parsed_rows),
            successful=0,
            anomalies_count=len(all_anomalies),
            file_name=csv_file.name,
        )

        successful = 0

        # Build a mapping of row_number -> parsed_row for conflict resolution
        row_by_number = {r['row_number']: r for r in parsed_rows}

        for row in parsed_rows:
            # Determine expense status
            exp_status = 'active'
            if row.get('_flag_cancelled'):
                exp_status = 'cancelled'
            elif row.get('_flag_duplicate'):
                exp_status = 'duplicate'
            elif row.get('_flag_bad_percentage'):
                exp_status = 'pending'
            elif not row['paid_by']:
                exp_status = 'pending'

            # Handle conflicting duplicates: if this row has a conflict
            # and notes indicate the other row is wrong, mark *this* as
            # active and the other will be handled when we reach it.
            # Special case: if _conflict_with exists and this row has
            # notes explaining the correction, keep this one active and
            # mark the earlier one as duplicate.
            if row.get('_flag_conflict') and row.get('_conflict_with'):
                if row['notes']:
                    # This row has explanatory notes -> it's the correction
                    exp_status = 'active'
                    # Mark the conflicting row as duplicate
                    conflict_row = row_by_number.get(row['_conflict_with'])
                    if conflict_row:
                        conflict_row['_force_duplicate'] = True
                else:
                    exp_status = 'duplicate'
            if row.get('_force_duplicate'):
                exp_status = 'duplicate'

            # Get or create payer user
            payer_user = None
            if row['paid_by']:
                payer_user, _ = _get_or_create_user(row['paid_by'])

            # Handle currency / exchange rate
            currency = row['currency']
            exchange_rate = Decimal('1.0')
            amount = row['amount'] or Decimal('0')

            if currency == 'USD':
                exchange_rate = USD_EXCHANGE_RATE
            amount_inr = (amount * exchange_rate).quantize(
                Decimal('0.01'), rounding=ROUND_HALF_UP
            )

            # Handle settlement conversion
            if row.get('_flag_settlement') and not row.get('_flag_cancelled'):
                if payer_user and row['split_with']:
                    receiver_name = row['split_with'][0]
                    receiver_user, _ = _get_or_create_user(receiver_name)
                    if receiver_user:
                        _ensure_membership(group, payer_user, row['date'])
                        _ensure_membership(group, receiver_user, row['date'])
                        Settlement.objects.create(
                            group=group,
                            paid_by=payer_user,
                            paid_to=receiver_user,
                            amount=abs(amount_inr),
                            currency='INR',
                            date=row['date'] or date.today(),
                            notes=row.get('notes', ''),
                            csv_row=row['row_number'],
                        )
                        successful += 1
                continue

            # Skip rows with no amount and no date
            if amount == Decimal('0') and exp_status == 'cancelled':
                # Still create the expense record for tracking
                pass
            if not row['date']:
                exp_status = 'pending'

            # Gather participant users
            participant_names = list(row['split_with'])
            if row['paid_by'] and row['paid_by'] not in participant_names:
                # Payer is often also a participant in equal splits
                pass
            participant_users = []
            for name in participant_names:
                u, _ = _get_or_create_user(name)
                if u:
                    participant_users.append(u)
                    _ensure_membership(group, u, row['date'])

            # Ensure payer has membership
            if payer_user and row['date']:
                _ensure_membership(group, payer_user, row['date'])

            # Determine split_type for DB
            db_split_type = row['split_type'] or 'equal'
            if db_split_type not in ('equal', 'unequal', 'percentage', 'share'):
                db_split_type = 'equal'

            # Create expense
            expense = Expense.objects.create(
                group=group,
                description=row['description'],
                amount=abs(amount),
                currency=currency,
                exchange_rate=exchange_rate,
                amount_inr=abs(amount_inr),
                paid_by=payer_user,
                date=row['date'] or date.today(),
                split_type=db_split_type,
                status=exp_status,
                notes=row.get('notes', ''),
                csv_row=row['row_number'],
            )

            # Create shares for active/pending expenses
            if exp_status in ('active', 'pending') and participant_users:
                shares = _calculate_shares(row, abs(amount_inr), participant_users)
                share_objects = []
                for s in shares:
                    share_objects.append(ExpenseShare(
                        expense=expense,
                        user=s['user'],
                        share_value=s['share_value'],
                        amount_owed=s['amount_owed'],
                    ))
                ExpenseShare.objects.bulk_create(share_objects)

            if exp_status == 'active':
                successful += 1

            # Link anomalies to expense
            for a in all_anomalies:
                if a['row'] == row['row_number']:
                    a['_expense_id'] = expense.id

        # Update report counts
        report.successful = successful
        report.anomalies_count = len(all_anomalies)
        report.save()

        # Create anomaly records
        for a in all_anomalies:
            related_expense_id = a.get('_expense_id')
            related_expense = None
            if related_expense_id:
                try:
                    related_expense = Expense.objects.get(pk=related_expense_id)
                except Expense.DoesNotExist:
                    pass

            ImportAnomaly.objects.create(
                report=report,
                row_number=a['row'],
                anomaly_type=a['type'],
                severity=a['severity'],
                description=a['description'],
                original_value=a.get('original', ''),
                corrected_value=a.get('corrected', ''),
                action_taken=a['action'],
                requires_approval=a.get('needs_approval', False),
                approved=None if a.get('needs_approval', False) else None,
                related_expense=related_expense,
            )

        return Response(
            ImportReportSerializer(report).data,
            status=status.HTTP_201_CREATED,
        )


class ImportReportView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, pk):
        try:
            report = ImportReport.objects.prefetch_related(
                'anomalies__related_expense'
            ).get(pk=pk)
        except ImportReport.DoesNotExist:
            return Response(
                {'error': 'Import report not found.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(ImportReportSerializer(report).data)


class AnomalyApproveView(APIView):
    permission_classes = [AllowAny]

    def patch(self, request, pk):
        try:
            anomaly = ImportAnomaly.objects.select_related(
                'related_expense'
            ).get(pk=pk)
        except ImportAnomaly.DoesNotExist:
            return Response(
                {'error': 'Anomaly not found.'},
                status=status.HTTP_404_NOT_FOUND,
            )

        approved = request.data.get('approved')
        if approved is None:
            return Response(
                {'error': 'Provide "approved": true or false.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        anomaly.approved = approved
        anomaly.save()

        expense = anomaly.related_expense

        if anomaly.anomaly_type in ('duplicate_exact', 'duplicate_conflict'):
            if approved and expense:
                # Approved = confirm it IS a duplicate -> delete it
                expense.status = 'duplicate'
                expense.save()
            elif not approved and expense:
                # Rejected = it's NOT a duplicate -> make it active
                expense.status = 'active'
                expense.save()
        elif anomaly.anomaly_type == 'percentage_not_100':
            if not approved and expense:
                expense.status = 'active'
                expense.save()
        elif anomaly.anomaly_type == 'missing_payer':
            if approved and expense:
                # If a corrected_value was provided (payer name)
                new_payer_name = request.data.get('corrected_value', '')
                if new_payer_name:
                    payer_user, _ = _get_or_create_user(new_payer_name)
                    if payer_user:
                        expense.paid_by = payer_user
                        expense.status = 'active'
                        expense.save()
                        anomaly.corrected_value = new_payer_name
                        anomaly.save()

        from .serializers import ImportAnomalySerializer
        return Response(ImportAnomalySerializer(anomaly).data)
