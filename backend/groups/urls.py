from django.urls import path

from . import views

urlpatterns = [
    path('', views.GroupListCreateView.as_view(), name='group-list-create'),
    path('<int:pk>/', views.GroupDetailView.as_view(), name='group-detail'),
    path(
        '<int:group_id>/members/',
        views.AddMemberView.as_view(),
        name='group-add-member',
    ),
    path(
        '<int:group_id>/members/<int:pk>/',
        views.UpdateMemberView.as_view(),
        name='group-update-member',
    ),
    path(
        '<int:group_id>/balances/',
        views.GroupBalancesView.as_view(),
        name='group-balances',
    ),
    path(
        '<int:group_id>/settlements/suggested/',
        views.SuggestedSettlementsView.as_view(),
        name='group-suggested-settlements',
    ),
]
