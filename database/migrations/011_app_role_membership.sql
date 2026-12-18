-- 011: let the database user the API connects as switch into vqe_app.
--
-- Locally the API connects as the superuser "postgres", which may SET ROLE to
-- any role. Managed databases (Neon, Supabase, AWS RDS, Render...) give you an
-- ordinary user with CREATEROLE instead. Since PostgreSQL 16 such a user can
-- create vqe_app (migration 009) but cannot SET ROLE to it until it is
-- explicitly a member, so every API request would fail.
--
-- If the grant is not possible (e.g. vqe_app was created by another user), the
-- migration still succeeds and says so; ask the database owner to run:
--     GRANT vqe_app TO <your api user>;
DO $$
BEGIN
    EXECUTE format('GRANT vqe_app TO %I', current_user);
EXCEPTION WHEN others THEN
    RAISE NOTICE 'Could not grant vqe_app to %: %. Run GRANT vqe_app TO % as its owner.',
        current_user, SQLERRM, current_user;
END $$;
