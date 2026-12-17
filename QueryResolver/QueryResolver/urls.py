"""
URL configuration for QueryResolver project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/', include('accounts.urls', namespace='accounts')),
    path('student/', include('student_app.urls', namespace='student_app')),
    path('teacher/', include('teacher_app.urls', namespace='teacher_app')),
    path('admin-panel/', include('admin_app.urls', namespace='admin_app')),
    path('queries/', include('queries.urls', namespace='queries')),   
    path('attachments/', include('attachments.urls', namespace='attachments')),
    path('subjects/', include('subjects.urls', namespace='subjects')),
    path('notifications/', include('notifications.urls', namespace='notifications')),    
    path("reports/", include(("reports.urls", "reports"), namespace="reports")),
    path('', include('core.urls')),  
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)

