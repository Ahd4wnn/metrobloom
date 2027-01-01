# Starts MetroBloom's own development database on port 5544. It never touches another PostgreSQL. Safe to run twice.
$ErrorActionPreference = 'Stop'
$bin = if ($env:PG_BIN) { $env:PG_BIN } else { 'D:\PostgreSQL\bin' }
$data = Join-Path $PSScriptRoot '..\.devdb\data'
$log = Join-Path $PSScriptRoot '..\.devdb\server.log'
if (-not (Test-Path "$data\PG_VERSION")) {
    New-Item -ItemType Directory -Force $data | Out-Null
    & "$bin\initdb.exe" -D $data -U metrobloom -A trust -E UTF8 --locale-provider=builtin --builtin-locale=C.UTF-8 --locale=C | Out-Null
    if ($LASTEXITCODE) { throw 'initdb failed' }
    # Speed over safety: this database only ever holds sample data.
    Add-Content "$data\postgresql.conf" "`nport = 5544`nlisten_addresses = '127.0.0.1'`nmax_connections = 400`nfsync = off`nsynchronous_commit = off`nfull_page_writes = off" -Encoding ascii
}
& "$bin\pg_isready.exe" -q -h 127.0.0.1 -p 5544
if ($LASTEXITCODE) {
    $p = Start-Process "$bin\pg_ctl.exe" -ArgumentList "start -w -D `"$data`" -l `"$log`"" -WindowStyle Hidden -PassThru
    $p.WaitForExit()
}
& "$bin\pg_isready.exe" -h 127.0.0.1 -p 5544
if ($LASTEXITCODE) { throw "The database did not start. See $log" }
$there = & "$bin\psql.exe" -h 127.0.0.1 -p 5544 -U metrobloom -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname = 'metrobloom_dev'"
if (-not $there) { & "$bin\createdb.exe" -h 127.0.0.1 -p 5544 -U metrobloom metrobloom_dev }
