from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Group, GroupMembership
from .serializers import GroupSerializer, GroupMembershipSerializer, AddMemberSerializer
from expenses.balance import calculate_balances, minimize_settlements

User = get_user_model()


class GroupListCreateView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        groups = Group.objects.all().prefetch_related('memberships__user')
        serializer = GroupSerializer(groups, many=True)
        return Response(serializer.data)

    def post(self, request):
        serializer = GroupSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = request.user if request.user.is_authenticated else None
        if not user:
            return Response(
                {'error': 'Authentication required to create a group.'},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        group = serializer.save(created_by=user)
        from datetime import date
        GroupMembership.objects.create(
            group=group, user=user, joined_at=date.today()
        )
        return Response(
            GroupSerializer(group).data,
            status=status.HTTP_201_CREATED,
        )


class GroupDetailView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, pk):
        try:
            group = Group.objects.prefetch_related('memberships__user').get(pk=pk)
        except Group.DoesNotExist:
            return Response(
                {'error': 'Group not found.'}, status=status.HTTP_404_NOT_FOUND
            )
        return Response(GroupSerializer(group).data)


class AddMemberView(APIView):
    permission_classes = [AllowAny]

    def post(self, request, group_id):
        try:
            group = Group.objects.get(pk=group_id)
        except Group.DoesNotExist:
            return Response(
                {'error': 'Group not found.'}, status=status.HTTP_404_NOT_FOUND
            )
        serializer = AddMemberSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = User.objects.get(pk=serializer.validated_data['user_id'])
        membership, created = GroupMembership.objects.get_or_create(
            group=group,
            user=user,
            joined_at=serializer.validated_data['joined_at'],
            defaults={'left_at': None},
        )
        if not created:
            return Response(
                {'error': 'Member already in group for this date.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(
            GroupMembershipSerializer(membership).data,
            status=status.HTTP_201_CREATED,
        )


class UpdateMemberView(APIView):
    permission_classes = [AllowAny]

    def patch(self, request, group_id, pk):
        try:
            membership = GroupMembership.objects.get(pk=pk, group_id=group_id)
        except GroupMembership.DoesNotExist:
            return Response(
                {'error': 'Membership not found.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        left_at = request.data.get('left_at')
        if left_at is not None:
            membership.left_at = left_at
            membership.save()
        return Response(GroupMembershipSerializer(membership).data)


class GroupBalancesView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, group_id):
        try:
            Group.objects.get(pk=group_id)
        except Group.DoesNotExist:
            return Response(
                {'error': 'Group not found.'}, status=status.HTTP_404_NOT_FOUND
            )
        balances = calculate_balances(group_id)
        user_ids = list(balances.keys())
        users = {u.id: u.username for u in User.objects.filter(id__in=user_ids)}
        result = []
        for uid, balance in balances.items():
            result.append({
                'user_id': uid,
                'username': users.get(uid, 'Unknown'),
                'balance': float(balance),
            })
        result.sort(key=lambda x: -x['balance'])
        return Response(result)


class SuggestedSettlementsView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, group_id):
        try:
            Group.objects.get(pk=group_id)
        except Group.DoesNotExist:
            return Response(
                {'error': 'Group not found.'}, status=status.HTTP_404_NOT_FOUND
            )
        balances = calculate_balances(group_id)
        transfers = minimize_settlements(balances)
        user_ids = set()
        for t in transfers:
            user_ids.add(t['from_id'])
            user_ids.add(t['to_id'])
        users = {u.id: u.username for u in User.objects.filter(id__in=user_ids)}
        for t in transfers:
            t['from_username'] = users.get(t['from_id'], 'Unknown')
            t['to_username'] = users.get(t['to_id'], 'Unknown')
        return Response(transfers)
