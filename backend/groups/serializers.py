from django.contrib.auth import get_user_model
from rest_framework import serializers

from .models import Group, GroupMembership

User = get_user_model()


class GroupMembershipSerializer(serializers.ModelSerializer):
    user_username = serializers.CharField(source='user.username', read_only=True)

    class Meta:
        model = GroupMembership
        fields = ['id', 'user', 'user_username', 'joined_at', 'left_at']
        read_only_fields = ['id']


class GroupSerializer(serializers.ModelSerializer):
    members = GroupMembershipSerializer(source='memberships', many=True, read_only=True)
    created_by_username = serializers.CharField(
        source='created_by.username', read_only=True
    )

    class Meta:
        model = Group
        fields = [
            'id', 'name', 'created_by', 'created_by_username',
            'created_at', 'members',
        ]
        read_only_fields = ['id', 'created_by', 'created_at']


class AddMemberSerializer(serializers.Serializer):
    user_id = serializers.IntegerField()
    joined_at = serializers.DateField()

    def validate_user_id(self, value):
        if not User.objects.filter(id=value).exists():
            raise serializers.ValidationError('User does not exist.')
        return value
