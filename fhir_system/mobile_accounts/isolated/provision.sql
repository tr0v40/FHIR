-- Executar somente pelo lançador, após o init e start do cluster dedicado.
SELECT current_setting('cluster_name') = :'expected'
   AND inet_server_addr() = '127.0.0.1'::inet AND inet_server_port() = 55432
   AND current_database() = 'postgres' AND current_user = 'telix_lab_admin'
   AND current_setting('server_version_num')::int / 10000 = 17 AS correct_cluster
\gset
\if :correct_cluster
BEGIN;
CREATE ROLE telix_dev_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION;
CREATE ROLE telix_test_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION;
\password telix_dev_app
\password telix_test_app
COMMIT;
CREATE DATABASE telix_mobile_dev OWNER telix_dev_app TEMPLATE template0;
CREATE DATABASE telix_mobile_test OWNER telix_test_app TEMPLATE template0;
REVOKE CONNECT ON DATABASE telix_mobile_dev FROM PUBLIC;
REVOKE CONNECT ON DATABASE telix_mobile_test FROM PUBLIC;
\else
DO $$ BEGIN RAISE EXCEPTION 'Cluster incorreto. Provisionamento cancelado.'; END $$;
\endif
