"""Roteamento principal: admin + rotas da aplicação 'loja'."""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "Padaria Doce Trigo — Administração"
admin.site.site_title = "Padaria Doce Trigo"
admin.site.index_title = "Gestão da padaria"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("loja.urls")),
]

if settings.DEBUG:
    # Serve as fotos enviadas pelo Admin durante o desenvolvimento.
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
