from django.db import models
from django.conf import settings


class ImportReport(models.Model):
    group = models.ForeignKey(
        'groups.Group', on_delete=models.CASCADE, related_name='import_reports'
    )
    imported_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE
    )
    imported_at = models.DateTimeField(auto_now_add=True)
    total_rows = models.IntegerField(default=0)
    successful = models.IntegerField(default=0)
    anomalies_count = models.IntegerField(default=0)
    file_name = models.CharField(max_length=255, default='')

    def __str__(self):
        return f'Import {self.id} - {self.file_name}'


class ImportAnomaly(models.Model):
    SEVERITY_CHOICES = [
        ('info', 'Info'),
        ('warning', 'Warning'),
        ('error', 'Error'),
    ]
    ACTION_CHOICES = [
        ('auto_corrected', 'Auto Corrected'),
        ('pending_approval', 'Pending Approval'),
        ('skipped', 'Skipped'),
        ('converted', 'Converted'),
    ]

    report = models.ForeignKey(
        ImportReport, on_delete=models.CASCADE, related_name='anomalies'
    )
    row_number = models.IntegerField()
    anomaly_type = models.CharField(max_length=50)
    severity = models.CharField(max_length=20, choices=SEVERITY_CHOICES)
    description = models.TextField()
    original_value = models.TextField(default='')
    corrected_value = models.TextField(default='', blank=True)
    action_taken = models.CharField(max_length=50, choices=ACTION_CHOICES)
    requires_approval = models.BooleanField(default=False)
    approved = models.BooleanField(null=True, blank=True)
    related_expense = models.ForeignKey(
        'expenses.Expense',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )

    def __str__(self):
        return f'Row {self.row_number}: {self.anomaly_type}'
