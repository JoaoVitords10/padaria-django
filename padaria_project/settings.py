"""Configurações do projeto Padaria Doce Trigo (Django 5.x)."""
import os
from decimal import Decimal
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# --- Segurança -------------------------------------------------------------
# Em produção, defina DJANGO_SECRET_KEY e DJANGO_DEBUG=0 nas variáveis de ambiente.
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "chave-apenas-para-desenvolvimento-troque-em-producao")
DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"
ALLOWED_HOSTS = [h.strip() for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost").split(",") if h.strip()]
CSRF_TRUSTED_ORIGINS = [
    o.strip() for o in os.environ.get("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",") if o.strip()
]

# --- Aplicações ------------------------------------------------------------
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "loja",  # aplicação da padaria
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "padaria_project.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "loja.context_processors.loja",  # variáveis globais dos templates
            ],
        },
    },
]

WSGI_APPLICATION = "padaria_project.wsgi.application"

# --- Banco de dados (SGBD) -------------------------------------------------
# Padrão: SQLite (zero configuração). Para PostgreSQL ou MySQL, defina DB_ENGINE.
DB_ENGINE = os.environ.get("DB_ENGINE", "sqlite")

if DB_ENGINE in ("postgres", "mysql"):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql" if DB_ENGINE == "postgres" else "django.db.backends.mysql",
            "NAME": os.environ.get("DB_NAME", "padaria"),
            "USER": os.environ.get("DB_USER", "padaria"),
            "PASSWORD": os.environ.get("DB_PASSWORD", ""),
            "HOST": os.environ.get("DB_HOST", "127.0.0.1"),
            "PORT": os.environ.get("DB_PORT", "5432" if DB_ENGINE == "postgres" else "3306"),
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# --- Idioma e fuso horário ---------------------------------------------------
LANGUAGE_CODE = "pt-br"
TIME_ZONE = "America/Sao_Paulo"
USE_I18N = True
USE_TZ = True

# --- Arquivos estáticos e de mídia (fotos dos produtos) ------------------------
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- Login ---------------------------------------------------------------------
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "home"
LOGOUT_REDIRECT_URL = "home"

# --- Regras de negócio da padaria ------------------------------------------------
NOME_LOJA = "Padaria Doce Trigo"
HORA_ABERTURA = 6               # primeiro horário de retirada: 06:00
HORA_FECHAMENTO = 20            # fecha às 20:00 (último horário: 19:30)
INTERVALO_RETIRADA_MIN = 30     # um horário de retirada a cada 30 minutos
ANTECEDENCIA_MIN = 20           # tempo mínimo entre o pedido e a retirada
CAPACIDADE_POR_HORARIO = 8      # limite de pedidos por faixa para evitar filas
TAXA_ENTREGA = Decimal("5.00")  # taxa fixa de entrega (R$)
FRETE_GRATIS_MINIMO = Decimal("60.00")  # pedidos a partir deste valor têm entrega grátis
HORARIOS_FORNADA = ["06:00", "08:00", "10:00", "12:00", "15:00", "17:00", "18:30"]
