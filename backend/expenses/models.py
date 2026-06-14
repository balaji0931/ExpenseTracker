from django.db import models
from django.conf import settings


class Expense(models.Model):
    STATUS_CHOICES = [
        ('active', 'Active'),
        ('pending', 'Pending Review'),
        ('cancelled', 'Cancelled'),
        ('duplicate', 'Duplicate'),
    ]
    SPLIT_CHOICES = [
        ('equal', 'Equal'),
        ('unequal', 'Unequal'),
        ('percentage', 'Percentage'),
        ('share', 'Share'),
    ]

    group = models.ForeignKey(
        'groups.Group', on_delete=models.CASCADE, related_name='expenses'
    )
    description = models.CharField(max_length=500)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3, default='INR')
    exchange_rate = models.DecimalField(
        max_digits=10, decimal_places=4, default=1.0
    )
    amount_inr = models.DecimalField(max_digits=12, decimal_places=2)
    paid_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='paid_expenses',
        null=True,
        blank=True,
    )
    date = models.DateField()
    split_type = models.CharField(max_length=20, choices=SPLIT_CHOICES)
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default='active'
    )
    notes = models.TextField(blank=True, default='')
    csv_row = models.IntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.description} - {self.amount} {self.currency}'


class ExpenseShare(models.Model):
    expense = models.ForeignKey(
        Expense, on_delete=models.CASCADE, related_name='shares'
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='expense_shares',
    )
    share_value = models.DecimalField(
        max_digits=10, decimal_places=4, null=True, blank=True
    )
    amount_owed = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        unique_together = ['expense', 'user']

    def __str__(self):
        return f'{self.user.username} owes {self.amount_owed} for {self.expense.description}'


class Settlement(models.Model):
    group = models.ForeignKey(
        'groups.Group', on_delete=models.CASCADE, related_name='settlements'
    )
    paid_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='settlements_paid',
    )
    paid_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='settlements_received',
    )
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3, default='INR')
    date = models.DateField()
    notes = models.TextField(blank=True, default='')
    csv_row = models.IntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.paid_by.username} -> {self.paid_to.username}: {self.amount}'
