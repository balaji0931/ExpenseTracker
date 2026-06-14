from decimal import Decimal, ROUND_HALF_UP

from django.contrib.auth import get_user_model
from rest_framework import serializers

from .models import Expense, ExpenseShare, Settlement

User = get_user_model()


class ExpenseShareSerializer(serializers.ModelSerializer):
    user_username = serializers.CharField(source='user.username', read_only=True)

    class Meta:
        model = ExpenseShare
        fields = ['id', 'user', 'user_username', 'share_value', 'amount_owed']
        read_only_fields = ['id']


class ExpenseSerializer(serializers.ModelSerializer):
    shares = ExpenseShareSerializer(many=True, read_only=True)
    paid_by_username = serializers.CharField(
        source='paid_by.username', read_only=True, default=None
    )

    class Meta:
        model = Expense
        fields = [
            'id', 'group', 'description', 'amount', 'currency',
            'exchange_rate', 'amount_inr', 'paid_by', 'paid_by_username',
            'date', 'split_type', 'status', 'notes', 'shares', 'created_at',
        ]
        read_only_fields = ['id', 'created_at']


class ParticipantField(serializers.Serializer):
    user_id = serializers.IntegerField()
    share_value = serializers.DecimalField(
        max_digits=10, decimal_places=4, required=False, allow_null=True, default=None
    )


class CreateExpenseSerializer(serializers.Serializer):
    description = serializers.CharField(max_length=500)
    amount = serializers.DecimalField(max_digits=12, decimal_places=2)
    currency = serializers.CharField(max_length=3, default='INR')
    exchange_rate = serializers.DecimalField(
        max_digits=10, decimal_places=4, default=Decimal('1.0')
    )
    paid_by = serializers.IntegerField(required=False, allow_null=True, default=None)
    date = serializers.DateField()
    split_type = serializers.ChoiceField(
        choices=['equal', 'unequal', 'percentage', 'share']
    )
    notes = serializers.CharField(required=False, default='', allow_blank=True)
    participants = ParticipantField(many=True)

    def validate_participants(self, value):
        if not value:
            raise serializers.ValidationError('At least one participant is required.')
        return value

    def create(self, validated_data):
        participants = validated_data.pop('participants')
        group_id = self.context['group_id']
        amount = validated_data['amount']
        exchange_rate = validated_data['exchange_rate']
        amount_inr = (amount * exchange_rate).quantize(
            Decimal('0.01'), rounding=ROUND_HALF_UP
        )
        split_type = validated_data['split_type']

        paid_by_id = validated_data.get('paid_by')
        paid_by_user = None
        if paid_by_id:
            try:
                paid_by_user = User.objects.get(pk=paid_by_id)
            except User.DoesNotExist:
                raise serializers.ValidationError({'paid_by': 'User does not exist.'})

        expense = Expense.objects.create(
            group_id=group_id,
            description=validated_data['description'],
            amount=amount,
            currency=validated_data['currency'],
            exchange_rate=exchange_rate,
            amount_inr=amount_inr,
            paid_by=paid_by_user,
            date=validated_data['date'],
            split_type=split_type,
            notes=validated_data.get('notes', ''),
        )

        # Calculate shares
        shares_to_create = []
        if split_type == 'equal':
            per_person = (amount_inr / len(participants)).quantize(
                Decimal('0.01'), rounding=ROUND_HALF_UP
            )
            for p in participants:
                shares_to_create.append(ExpenseShare(
                    expense=expense,
                    user_id=p['user_id'],
                    share_value=Decimal('1'),
                    amount_owed=per_person,
                ))
        elif split_type == 'unequal':
            for p in participants:
                shares_to_create.append(ExpenseShare(
                    expense=expense,
                    user_id=p['user_id'],
                    share_value=p.get('share_value'),
                    amount_owed=(p.get('share_value') or Decimal('0')).quantize(
                        Decimal('0.01'), rounding=ROUND_HALF_UP
                    ),
                ))
        elif split_type == 'percentage':
            for p in participants:
                sv = p.get('share_value') or Decimal('0')
                owed = (amount_inr * sv / Decimal('100')).quantize(
                    Decimal('0.01'), rounding=ROUND_HALF_UP
                )
                shares_to_create.append(ExpenseShare(
                    expense=expense,
                    user_id=p['user_id'],
                    share_value=sv,
                    amount_owed=owed,
                ))
        elif split_type == 'share':
            total_shares = sum(
                p.get('share_value') or Decimal('0') for p in participants
            )
            for p in participants:
                sv = p.get('share_value') or Decimal('0')
                if total_shares > 0:
                    owed = (amount_inr * sv / total_shares).quantize(
                        Decimal('0.01'), rounding=ROUND_HALF_UP
                    )
                else:
                    owed = Decimal('0.00')
                shares_to_create.append(ExpenseShare(
                    expense=expense,
                    user_id=p['user_id'],
                    share_value=sv,
                    amount_owed=owed,
                ))

        ExpenseShare.objects.bulk_create(shares_to_create)
        return expense


class SettlementSerializer(serializers.ModelSerializer):
    paid_by_username = serializers.CharField(
        source='paid_by.username', read_only=True
    )
    paid_to_username = serializers.CharField(
        source='paid_to.username', read_only=True
    )

    class Meta:
        model = Settlement
        fields = [
            'id', 'group', 'paid_by', 'paid_by_username',
            'paid_to', 'paid_to_username', 'amount', 'currency',
            'date', 'notes', 'created_at',
        ]
        read_only_fields = ['id', 'created_at']


class CreateSettlementSerializer(serializers.Serializer):
    paid_by = serializers.IntegerField()
    paid_to = serializers.IntegerField()
    amount = serializers.DecimalField(max_digits=12, decimal_places=2)
    currency = serializers.CharField(max_length=3, default='INR')
    date = serializers.DateField()
    notes = serializers.CharField(required=False, default='', allow_blank=True)

    def create(self, validated_data):
        group_id = self.context['group_id']
        settlement = Settlement.objects.create(
            group_id=group_id,
            paid_by_id=validated_data['paid_by'],
            paid_to_id=validated_data['paid_to'],
            amount=validated_data['amount'],
            currency=validated_data.get('currency', 'INR'),
            date=validated_data['date'],
            notes=validated_data.get('notes', ''),
        )
        return settlement
