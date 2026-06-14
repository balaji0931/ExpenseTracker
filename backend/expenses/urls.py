from django.urls import path

from . import views

urlpatterns = [
    path(
        'groups/<int:group_id>/expenses/',
        views.ExpenseListCreateView.as_view(),
        name='expense-list-create',
    ),
    path(
        '<int:pk>/',
        views.ExpenseDetailView.as_view(),
        name='expense-detail',
    ),
    path(
        'groups/<int:group_id>/settlements/',
        views.SettlementListCreateView.as_view(),
        name='settlement-list-create',
    ),
    path(
        'groups/<int:group_id>/balances/<int:user_id>/',
        views.BalanceDetailView.as_view(),
        name='balance-detail',
    ),
]
