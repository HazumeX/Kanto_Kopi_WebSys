from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve

admin.site.site_header = 'Kanto Coffee Administration'
admin.site.site_title = 'Kanto Coffee Admin'
admin.site.index_title = 'Back-office data'

urlpatterns = [
    path('django-admin/', admin.site.urls),
    path('', include('core.urls')),
    # Serve uploaded & seeded product images in both local dev and free cloud deployments
    re_path(r'^media/(?P<path>.*)$', serve, {'document_root': settings.MEDIA_ROOT}),
]
