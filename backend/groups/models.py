from django.db import models
from django.conf import settings


class Group(models.Model):
    name = models.CharField(max_length=200)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='created_groups',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class GroupMembership(models.Model):
    group = models.ForeignKey(
        Group, on_delete=models.CASCADE, related_name='memberships'
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='group_memberships',
    )
    joined_at = models.DateField()
    left_at = models.DateField(null=True, blank=True)

    class Meta:
        unique_together = ['group', 'user', 'joined_at']

    def __str__(self):
        status = 'active' if not self.left_at else f'left {self.left_at}'
        return f'{self.user.username} in {self.group.name} ({status})'
