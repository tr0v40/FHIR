import os
from pathlib import Path

# Diretório Base do Projeto
BASE_DIR = Path(__file__).resolve().parent.parent

# Configurações Básicas do Django

SECRET_KEY = os.getenv(
    "DJANGO_SECRET_KEY", "chave-secreta"
)  # Usa 'chave-secreta' se não houver .env
DEBUG = False


ALLOWED_HOSTS = [
    "127.0.0.1",
    "localhost",
    "0.0.0.0",
    "cadastros.telix.inf.br",
    "tratamentos.telix.inf.br",
    "www.telix.health",
    "telix.health",
    "www.telix.inf.br",
    "telix.inf.br",
]

CSRF_TRUSTED_ORIGINS = [
    "https://cadastros.telix.inf.br",
    "https://tratamentos.telix.inf.br",
]

DATA_UPLOAD_MAX_NUMBER_FIELDS = 20000
DATA_UPLOAD_MAX_MEMORY_SIZE = 30 * 1024 * 1024

# Configuração do Banco de Dados (PostgreSQL)
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.getenv("POSTGRES_DB", "fhir_db"),
        "USER": os.getenv("POSTGRES_USER", "fhir_user"),
        "PASSWORD": os.getenv("POSTGRES_PASSWORD", "fhir_password"),
        "HOST": os.getenv("POSTGRES_HOST", "localhost"),
        "PORT": os.getenv("POSTGRES_PORT", "5432"),
    }
}
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

REACT_BUILD_DIR = BASE_DIR / "frontend" / "build"

# Endereço do React conforme o ambiente
REACT_FRONTEND_URL = os.getenv("REACT_FRONTEND_URL", "")

STATICFILES_DIRS = [
    BASE_DIR / "static",
    REACT_BUILD_DIR / "static",
]

STATICFILES_STORAGE = "whitenoise.storage.CompressedManifestStaticFilesStorage"


# Arquivos de Mídia (para uploads de arquivos, como imagens)
MEDIA_URL = "/media/"
MEDIA_ROOT = os.path.join(BASE_DIR, "media")

# Instalar apps
INSTALLED_APPS = [
    'mobile_accounts.apps.MobileAccountsConfig',
    "jazzmin",
    "corsheaders",
    "fhir_system",
    "import_export",
    "django_extensions",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "core",  
    "django.contrib.sites",  
    "rest_framework",
    "rest_framework.authtoken",
    "api", 
]


SITE_ID = 2

LANGUAGE_CODE = 'pt-br'
USE_L10N = True

DECIMAL_SEPARATOR = ','


MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "core.middleware.DomainRoutingMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware", 
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

CORS_ALLOW_ALL_ORIGINS = True

# Configurações de URLs e Templates
ROOT_URLCONF = "fhir_system.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [
            BASE_DIR / "templates",                
            BASE_DIR / "frontend" / "build",        
        ],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "core.context_processors.footer_listas",
            ],
        },
    },
]


# settings.py

if not DEBUG:

    SECURE_SSL_REDIRECT = False


    
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

    # HSTS - Essa configuração ajuda os navegadores a forçar HTTPS no futuro.
    SECURE_HSTS_SECONDS = 31536000  # 1 ano de duração
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True  # HSTS para todos os subdomínios
    SECURE_HSTS_PRELOAD = True  





# Configuração de WSGI
WSGI_APPLICATION = "fhir_system.wsgi.application"

# Configuração do Jazzmin (Admin Customizado)
JAZZMIN_SETTINGS = {
    "site_title": "Sistema Telix",
    "site_header": "Sistema Telix",
    "site_brand": "Sistema Telix",
    "welcome_sign": "Bem-vindo ao Sistema Telix",
    "copyright": "Telix © 2026",
    "site_logo": "img/logo.png",
    "login_logo": "img/logo.png",
    "site_icon": "img/favicon.png",

    "search_model": ["core.ResourceStudyReport"],
    "user_avatar": None,
    "show_sidebar": True,
    "navigation_expanded": True,

    "icons": {
        "auth.User": "fas fa-user",
        "auth.Group": "fas fa-users",
        "core.ResourceStudyReport": "fas fa-file-medical-alt",
    },

    "custom_links": {
        "core": [
            {
                "name": "Ver Relatórios",
                "url": "admin:relatorios-dashboard",
                "icon": "fas fa-chart-bar",
            }
        ]
    },

    "show_ui_builder": False,
}


AUTHENTICATION_BACKENDS = [
    "core.auth_backends.SecureModelBackend",
]
# Configurações de Senha
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"
    },
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Configuração de Internacionalização
LANGUAGE_CODE = 'pt-br'
TIME_ZONE = 'America/Sao_Paulo'
USE_I18N = True
USE_TZ = True

# SMTP exclusivo do Telix Mobile.
TELIX_MOBILE_SMTP_FILE = (
    "/home/telix/.config/telix-mobile/smtp.json"
)

# Chave Primária Padrão
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Definições de login e logout
LOGIN_REDIRECT_URL = "/admin/"  # Redireciona para a administração após login
LOGOUT_REDIRECT_URL = "/accounts/login/"  # Redireciona para login após logout

# Arquivos Estáticos e de Mídia
if DEBUG:
    STATICFILES_DIRS = [BASE_DIR / "static"]  # Para desenvolvimento
    STATIC_ROOT = BASE_DIR / "staticfiles"  # Para coletar arquivos estáticos
    MEDIA_URL = "/media/"
    MEDIA_ROOT = BASE_DIR / "media"  # Local de armazenamento de uploads de mídia


