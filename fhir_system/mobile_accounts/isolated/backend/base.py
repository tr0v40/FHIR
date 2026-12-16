from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db.backends.postgresql.base import DatabaseWrapper as PostgreSQLWrapper

from ..cluster import HOST, PORT, ROLES, identity
from ..runtime import current, validate


class DatabaseWrapper(PostgreSQLWrapper):
    def _nodb_cursor(self):
        # O backend padrão tenta "postgres" e depois outro banco disponível.
        raise ImproperlyConfigured("Conexões auxiliares estão desabilitadas.")

    def get_connection_params(self):
        validate(
            current(), settings.DATABASES, settings.DATABASE_ROUTERS, self.alias, self.settings_dict
        )
        return super().get_connection_params()

    def get_new_connection(self, conn_params):
        scope = current()
        if conn_params != self.get_connection_params() or identity(running=True) != scope.marker:
            raise ImproperlyConfigured("Destino PostgreSQL inesperado.")
        connection = super().get_new_connection(conn_params)
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT current_database(), current_user, host(inet_server_addr()), "
                    "inet_server_port(), current_setting('cluster_name'), "
                    "current_setting('search_path'), current_setting('server_version_num')::int / 10000, "
                    "rolsuper, rolcreatedb, rolcreaterole FROM pg_catalog.pg_roles WHERE rolname=current_user"
                )
                expected = (
                    scope.database, ROLES[scope.database], HOST, int(PORT), scope.marker,
                    scope.schema, 17, False, False, False,
                )
                if cursor.fetchone() != expected:
                    raise ImproperlyConfigured("O servidor não pertence ao laboratório autorizado.")
            connection.rollback()
            return connection
        except BaseException:
            connection.close()
            raise
