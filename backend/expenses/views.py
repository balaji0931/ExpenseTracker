from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .balance import get_balance_details
from .models import Expense, Settlement
from .serializers import (
    CreateExpenseSerializer,
    CreateSettlementSerializer,
    ExpenseSerializer,
    SettlementSerializer,
)


class ExpenseListCreateView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, group_id):
        expenses = (
            Expense.objects.filter(group_id=group_id)
            .select_related('paid_by')
            .prefetch_related('shares__user')
            .order_by('-date', '-id')
        )
        return Response(ExpenseSerializer(expenses, many=True).data)

    def post(self, request, group_id):
        serializer = CreateExpenseSerializer(
            data=request.data,
            context={'group_id': group_id},
        )
        serializer.is_valid(raise_exception=True)
        expense = serializer.save()
        return Response(
            ExpenseSerializer(expense).data,
            status=status.HTTP_201_CREATED,
        )


class ExpenseDetailView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, pk):
        try:
            expense = (
                Expense.objects.select_related('paid_by')
                .prefetch_related('shares__user')
                .get(pk=pk)
            )
        except Expense.DoesNotExist:
            return Response(
                {'error': 'Expense not found.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(ExpenseSerializer(expense).data)

    def put(self, request, pk):
        try:
            expense = Expense.objects.get(pk=pk)
        except Expense.DoesNotExist:
            return Response(
                {'error': 'Expense not found.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        serializer = ExpenseSerializer(expense, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    def delete(self, request, pk):
        try:
            expense = Expense.objects.get(pk=pk)
        except Expense.DoesNotExist:
            return Response(
                {'error': 'Expense not found.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        expense.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class SettlementListCreateView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, group_id):
        settlements = (
            Settlement.objects.filter(group_id=group_id)
            .select_related('paid_by', 'paid_to')
            .order_by('-date', '-id')
        )
        return Response(SettlementSerializer(settlements, many=True).data)

    def post(self, request, group_id):
        serializer = CreateSettlementSerializer(
            data=request.data,
            context={'group_id': group_id},
        )
        serializer.is_valid(raise_exception=True)
        settlement = serializer.save()
        return Response(
            SettlementSerializer(settlement).data,
            status=status.HTTP_201_CREATED,
        )


class BalanceDetailView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, group_id, user_id):
        details = get_balance_details(group_id, user_id)
        return Response(details)
