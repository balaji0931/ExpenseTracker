from django.contrib import admin
from django.urls import path, include, re_path
from django.views.generic import TemplateView

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/auth/', include('accounts.urls')),
    path('api/groups/', include('groups.urls')),
    path('api/expenses/', include('expenses.urls')),
    path('api/import/', include('importer.urls')),

    # catch-all: serve React SPA for any non-api route
    re_path(r'^(?!api/|admin/|assets/).*$', TemplateView.as_view(template_name='index.html')),
]
