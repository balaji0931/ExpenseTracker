from decimal import Decimal
from difflib import SequenceMatcher


def similarity(a, b):
    """Simple string similarity ratio."""
    return SequenceMatcher(None, a.lower(), b.lower()).ratio()


def detect_anomalies(parsed_rows, all_anomalies):
    """
    Run all anomaly detection rules on the parsed rows.
    Appends new anomalies to all_anomalies list.
    Returns annotated rows with flags.
    """

    # Rule 1: Detect duplicate expenses
    for i, row1 in enumerate(parsed_rows):
        for j, row2 in enumerate(parsed_rows):
            if j <= i:
                continue
            if not row1['date'] or not row2['date'] or row1['date'] != row2['date']:
                continue

            desc_sim = similarity(row1['description'], row2['description'])
            if desc_sim < 0.45:
                continue

            same_payer = row1['paid_by'] and row1['paid_by'] == row2['paid_by']

            if same_payer and desc_sim > 0.6:
                if row1['amount'] == row2['amount']:
                    # Exact duplicate - same payer, same amount
                    all_anomalies.append({
                        'row': row2['row_number'],
                        'type': 'duplicate_exact',
                        'severity': 'warning',
                        'description': (
                            f'Possible duplicate of row '
                            f'{row1["row_number"]}: '
                            f'"{row1["description"]}" and '
                            f'"{row2["description"]}" - same date, '
                            f'payer, amount'
                        ),
                        'original': row2['description'],
                        'corrected': (
                            f'Duplicate of row {row1["row_number"]}'
                        ),
                        'action': 'pending_approval',
                        'needs_approval': True,
                    })
                    row2['_flag_duplicate'] = True
                    row2['_duplicate_of'] = row1['row_number']
                else:
                    # Same payer, different amounts
                    all_anomalies.append({
                        'row': row1['row_number'],
                        'type': 'duplicate_conflict',
                        'severity': 'warning',
                        'description': (
                            f'Conflicting entries: row '
                            f'{row1["row_number"]} '
                            f'("{row1["description"]}" '
                            f'{row1["amount"]}) vs row '
                            f'{row2["row_number"]} '
                            f'("{row2["description"]}" '
                            f'{row2["amount"]}). Note on row '
                            f'{row2["row_number"]}: '
                            f'"{row2["notes"]}"'
                        ),
                        'original': (
                            f'{row1["amount"]} vs {row2["amount"]}'
                        ),
                        'corrected': '',
                        'action': 'pending_approval',
                        'needs_approval': True,
                    })
                    row1['_flag_conflict'] = True
                    row2['_flag_conflict'] = True
                    row2['_conflict_with'] = row1['row_number']
            elif not same_payer and desc_sim > 0.45:
                # Different payers logged the same expense (e.g. Thalassa dinner)
                all_anomalies.append({
                    'row': row2['row_number'],
                    'type': 'duplicate_conflict',
                    'severity': 'warning',
                    'description': (
                        f'Possible double-logged expense: row '
                        f'{row1["row_number"]} '
                        f'("{row1["description"]}" {row1["amount"]} by {row1["paid_by"]}) '
                        f'vs row {row2["row_number"]} '
                        f'("{row2["description"]}" {row2["amount"]} by {row2["paid_by"]}). '
                        f'Note: "{row2["notes"]}"'
                    ),
                    'original': (
                        f'{row1["paid_by"]}:{row1["amount"]} vs {row2["paid_by"]}:{row2["amount"]}'
                    ),
                    'corrected': '',
                    'action': 'pending_approval',
                    'needs_approval': True,
                })
                row1['_flag_conflict'] = True
                row2['_flag_conflict'] = True
                row2['_conflict_with'] = row1['row_number']

    # Rule 2: Detect settlements disguised as expenses
    for row in parsed_rows:
        desc_lower = row['description'].lower()
        notes_lower = row['notes'].lower()
        is_settlement = False

        if 'paid' in desc_lower and 'back' in desc_lower:
            is_settlement = True
        if 'settlement' in notes_lower or 'settlement' in desc_lower:
            is_settlement = True
        if 'deposit' in desc_lower and len(row['split_with']) <= 1:
            is_settlement = True
        if (
            not row['split_type']
            and row['paid_by']
            and len(row['split_with']) == 1
        ):
            is_settlement = True

        if is_settlement:
            all_anomalies.append({
                'row': row['row_number'],
                'type': 'settlement_as_expense',
                'severity': 'warning',
                'description': (
                    f'"{row["description"]}" appears to be a '
                    f'settlement/payment, not a shared expense. '
                    f'Converting to settlement record.'
                ),
                'original': row['description'],
                'corrected': 'Converted to settlement',
                'action': 'converted',
                'needs_approval': False,
            })
            row['_flag_settlement'] = True

    # Rule 3: Zero amount
    for row in parsed_rows:
        if row['amount'] is not None and row['amount'] == Decimal('0'):
            all_anomalies.append({
                'row': row['row_number'],
                'type': 'zero_amount',
                'severity': 'warning',
                'description': (
                    f'"{row["description"]}" has zero amount. '
                    f'Notes: "{row["notes"]}". Marking as cancelled.'
                ),
                'original': '0',
                'corrected': 'Cancelled',
                'action': 'auto_corrected',
                'needs_approval': False,
            })
            row['_flag_cancelled'] = True

    # Rule 4: Negative amount (refund)
    for row in parsed_rows:
        if row['amount'] is not None and row['amount'] < 0:
            all_anomalies.append({
                'row': row['row_number'],
                'type': 'negative_amount',
                'severity': 'info',
                'description': (
                    f'"{row["description"]}" has negative amount '
                    f'({row["amount"]} {row["currency"]}). '
                    f'Treating as a refund/credit.'
                ),
                'original': str(row['amount']),
                'corrected': 'Treated as refund',
                'action': 'auto_corrected',
                'needs_approval': False,
            })
            row['_flag_refund'] = True

    # Rule 5: Percentage split doesn't sum to 100
    for row in parsed_rows:
        if row['split_type'] == 'percentage' and row['split_details']:
            total_pct = sum(row['split_details'].values())
            if total_pct != Decimal('100'):
                all_anomalies.append({
                    'row': row['row_number'],
                    'type': 'percentage_not_100',
                    'severity': 'error',
                    'description': (
                        f'Percentage split sums to {total_pct}% instead '
                        f'of 100%. Details: {dict(row["split_details"])}'
                    ),
                    'original': f'{total_pct}%',
                    'corrected': '',
                    'action': 'pending_approval',
                    'needs_approval': True,
                })
                row['_flag_bad_percentage'] = True

    # Rule 6: Fuzzy name matching (detect potential aliases)
    known_names = set()
    for row in parsed_rows:
        if row['paid_by']:
            known_names.add(row['paid_by'])
        for name in row['split_with']:
            if name:
                known_names.add(name)

    name_list = sorted(known_names)
    for i_idx, n1 in enumerate(name_list):
        for j_idx, n2 in enumerate(name_list):
            if j_idx <= i_idx:
                continue
            if n1 != n2 and (
                n1.startswith(n2.split()[0]) or n2.startswith(n1.split()[0])
            ):
                sim = similarity(n1, n2)
                if 0.5 < sim < 1.0 and n1 != n2:
                    for row in parsed_rows:
                        if row['paid_by'] in (n1, n2):
                            longer_name = n1 if len(n1) > len(n2) else n2
                            shorter_name = n2 if len(n1) > len(n2) else n1
                            if (
                                row['paid_by'] == longer_name
                                and not row.get('_name_checked')
                            ):
                                all_anomalies.append({
                                    'row': row['row_number'],
                                    'type': 'fuzzy_name_match',
                                    'severity': 'warning',
                                    'description': (
                                        f'Payer "{longer_name}" might be '
                                        f'"{shorter_name}". Mapping to '
                                        f'"{shorter_name}".'
                                    ),
                                    'original': longer_name,
                                    'corrected': shorter_name,
                                    'action': 'pending_approval',
                                    'needs_approval': True,
                                })
                                row['paid_by'] = shorter_name
                                row['_name_checked'] = True

    # Rule 7: Inactive member in split
    for row in parsed_rows:
        if (
            row['date']
            and row['date'].month >= 4
            and row['date'].year == 2026
        ):
            if 'Meera' in row['split_with']:
                all_anomalies.append({
                    'row': row['row_number'],
                    'type': 'inactive_member_included',
                    'severity': 'warning',
                    'description': (
                        f'Meera is included in split for '
                        f'"{row["description"]}" dated {row["date"]}, '
                        f'but she moved out end of March.'
                    ),
                    'original': 'Meera in split_with',
                    'corrected': 'Remove Meera from split',
                    'action': 'pending_approval',
                    'needs_approval': True,
                })
                row['_flag_inactive_member'] = True

    # Rule 8: split_type / split_details mismatch
    for row in parsed_rows:
        if row['split_type'] == 'equal' and row['split_details']:
            all_anomalies.append({
                'row': row['row_number'],
                'type': 'split_type_mismatch',
                'severity': 'info',
                'description': (
                    f'split_type is "equal" but split_details provided: '
                    f'{dict(row["split_details"])}. Using equal split, '
                    f'ignoring details.'
                ),
                'original': (
                    f'equal with details {dict(row["split_details"])}'
                ),
                'corrected': 'Using equal split',
                'action': 'auto_corrected',
                'needs_approval': False,
            })

    # Rule 9: Temporary/unknown participant
    core_members = {'Aisha', 'Rohan', 'Priya', 'Meera', 'Dev', 'Sam'}
    for row in parsed_rows:
        for name in row['split_with']:
            if name and name not in core_members:
                notes_lower = row.get('notes', '').lower()
                if "'" in name or 'friend' in notes_lower:
                    all_anomalies.append({
                        'row': row['row_number'],
                        'type': 'temporary_participant',
                        'severity': 'info',
                        'description': (
                            f'"{name}" appears to be a temporary/guest '
                            f'participant. Creating as guest user.'
                        ),
                        'original': name,
                        'corrected': f'Guest user: {name}',
                        'action': 'auto_corrected',
                        'needs_approval': False,
                    })

    return parsed_rows, all_anomalies
