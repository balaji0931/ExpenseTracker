from rest_framework import serializers

from .models import ImportAnomaly, ImportReport


class ImportAnomalySerializer(serializers.ModelSerializer):
    class Meta:
        model = ImportAnomaly
        fields = [
            'id', 'report', 'row_number', 'anomaly_type', 'severity',
            'description', 'original_value', 'corrected_value',
            'action_taken', 'requires_approval', 'approved',
            'related_expense',
        ]
        read_only_fields = ['id']


class ImportReportSerializer(serializers.ModelSerializer):
    anomalies = ImportAnomalySerializer(many=True, read_only=True)
    imported_by_username = serializers.CharField(
        source='imported_by.username', read_only=True
    )

    class Meta:
        model = ImportReport
        fields = [
            'id', 'group', 'imported_by', 'imported_by_username',
            'imported_at', 'total_rows', 'successful',
            'anomalies_count', 'file_name', 'anomalies',
        ]
        read_only_fields = ['id', 'imported_at']
