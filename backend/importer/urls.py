from django.urls import path

from . import views

urlpatterns = [
    path(
        '<int:group_id>/upload/',
        views.ImportCSVView.as_view(),
        name='import-csv',
    ),
    path(
        'reports/<int:pk>/',
        views.ImportReportView.as_view(),
        name='import-report',
    ),
    path(
        'anomalies/<int:pk>/approve/',
        views.AnomalyApproveView.as_view(),
        name='anomaly-approve',
    ),
]
