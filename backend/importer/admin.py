from django.contrib import admin
from .models import ImportReport, ImportAnomaly

@admin.register(ImportReport)
class ImportReportAdmin(admin.ModelAdmin):
    list_display = ('id', 'group', 'imported_by', 'imported_at', 'total_rows', 'anomalies_count')

@admin.register(ImportAnomaly)
class ImportAnomalyAdmin(admin.ModelAdmin):
    list_display = ('id', 'report', 'row_number', 'anomaly_type', 'severity', 'action_taken', 'approved')
    list_filter = ('severity', 'action_taken', 'requires_approval', 'approved')
