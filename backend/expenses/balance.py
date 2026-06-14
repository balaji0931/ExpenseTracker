from decimal import Decimal
from collections import defaultdict

from .models import Expense, ExpenseShare, Settlement


def calculate_balances(group_id):
    """
    Calculate net balance for each member in a group.
    Positive = others owe you.  Negative = you owe others.

    Logic:
    - For each active expense, the payer gets credit equal to amount_inr
    - Each participant gets debited by their amount_owed
    - Settlements reduce the payer's balance and increase the receiver's
    """
    balances = defaultdict(lambda: Decimal('0.00'))

    expenses = Expense.objects.filter(
        group_id=group_id,
        status='active',
    ).prefetch_related('shares')

    for expense in expenses:
        if expense.paid_by_id:
            balances[expense.paid_by_id] += expense.amount_inr

        for share in expense.shares.all():
            balances[share.user_id] -= share.amount_owed

    # Apply settlements
    settlements = Settlement.objects.filter(group_id=group_id)
    for s in settlements:
        balances[s.paid_by_id] -= s.amount
        balances[s.paid_to_id] += s.amount

    return dict(balances)


def get_balance_details(group_id, user_id):
    """
    Return itemized list of expenses affecting a user's balance.
    This addresses Rohan's requirement: see exactly which expenses make up
    the balance.
    """
    details = []
    expenses = Expense.objects.filter(
        group_id=group_id,
        status='active',
    ).prefetch_related('shares')

    for expense in expenses:
        user_share = expense.shares.filter(user_id=user_id).first()
        paid = expense.amount_inr if expense.paid_by_id == user_id else Decimal('0.00')
        owed = user_share.amount_owed if user_share else Decimal('0.00')
        net = paid - owed

        if net != Decimal('0.00'):
            details.append({
                'expense_id': expense.id,
                'description': expense.description,
                'date': expense.date,
                'paid': float(paid),
                'owed': float(owed),
                'net': float(net),
            })

    return details


def minimize_settlements(balances):
    """
    Given {user_id: net_balance}, compute minimum transfers.
    Uses greedy algorithm: match largest creditor with largest debtor.
    Returns list of dicts with from_id, to_id, amount.
    """
    creditors = []
    debtors = []

    for uid, bal in balances.items():
        bal = Decimal(str(bal))
        if bal > Decimal('0.01'):
            creditors.append([uid, bal])
        elif bal < Decimal('-0.01'):
            debtors.append([uid, -bal])

    creditors.sort(key=lambda x: -x[1])
    debtors.sort(key=lambda x: -x[1])

    transfers = []
    i, j = 0, 0
    while i < len(creditors) and j < len(debtors):
        amount = min(creditors[i][1], debtors[j][1])
        transfers.append({
            'from_id': debtors[j][0],
            'to_id': creditors[i][0],
            'amount': float(amount.quantize(Decimal('0.01'))),
        })
        creditors[i][1] -= amount
        debtors[j][1] -= amount
        if creditors[i][1] < Decimal('0.01'):
            i += 1
        if debtors[j][1] < Decimal('0.01'):
            j += 1

    return transfers
