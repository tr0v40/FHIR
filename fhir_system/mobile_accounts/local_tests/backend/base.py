from django.core.exceptions import ImproperlyConfigured
from django.db.backends.postgresql.base import DatabaseWrapper as PostgreSQLWrapper

from ..scope import owned_oid, server_identity, validate_config, validate_django


class DatabaseWrapper(PostgreSQLWrapper):
    def _nodb_cursor(self):
        # Não permitir a tentativa de conexão auxiliar e o fallback do Django.
        raise ImproperlyConfigured("Manutenção pelo Django desabilitada.")

    def get_connection_params(self):
        if self.alias != "default":
            raise ImproperlyConfigured("Somente o alias default está autorizado.")
        validate_config(validate_django(), self.settings_dict)
        return super().get_connection_params()

    def get_new_connection(self, conn_params):
        target = validate_django()
        if conn_params != self.get_connection_params():
            raise ImproperlyConfigured("Parâmetros PostgreSQL alterados.")
        raw = super().get_new_connection(conn_params)
        try:
            with raw.cursor() as cursor:
                if (
                    server_identity(cursor, target.database) != target.server_start
                    or owned_oid(cursor, target.database) != target.oid
                ):
                    raise ImproperlyConfigured("O destino não pertence a esta execução.")
                cursor.execute("SELECT current_schema()")
                if cursor.fetchone() != (target.schema,):
                    raise ImproperlyConfigured("Esquema PostgreSQL inesperado.")
            raw.rollback()
            return raw
        except BaseException:
            raw.close()
            raise
