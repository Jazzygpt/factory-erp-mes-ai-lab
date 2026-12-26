@echo off
rem Adds the shared list of objects to the lab's MES database. Existing tables are only read, never changed.
rem Safe to run again. Run it again after adding the camera or lidar tables.
setlocal
cd /d "%~dp0"
set DB=automotive-assembly-lab-postgres-1
docker exec -i %DB% psql -q -U factory -d manufacturing -v ON_ERROR_STOP=1 < shared_objects.sql || goto failed
docker exec %DB% psql -U factory -d manufacturing -c "SELECT from_type, link, to_type, count(*) FROM shared.link GROUP BY 1, 2, 3 ORDER BY 1, 2" || goto failed
echo RESULT: PASS
exit /b 0
:failed
echo RESULT: STOPPED at the step above. The database keeps all of the change or none of it.
exit /b 1
