# เปิดระบบทั้งหมด: ฐานข้อมูล, backend, หน้าเว็บ และตัวตรวจโค้ด
# ส่วนที่เปิดอยู่แล้วจะใช้ต่อ สคริปต์นี้ไม่ปิดโปรแกรมใด
param([switch]$NoBrowser)

$root = $PSScriptRoot
& (Join-Path $root 'scripts\thai-font.ps1')
$backend = Join-Path $root 'backend'
$frontend = Join-Path $root 'frontend'
$python = Join-Path $backend '.venv\Scripts\python.exe'
$apiUrl = 'http://127.0.0.1:8000/api/health'
$webUrl = 'http://localhost:5173'

function Stop-WithError([string]$message) {
    Write-Host "ผิดพลาด: $message" -ForegroundColor Red
    exit 1
}

function Test-Url([string]$url) {
    curl.exe --silent --fail --max-time 3 --output NUL $url
    return $LASTEXITCODE -eq 0
}

function Wait-Until([scriptblock]$check, [int]$seconds) {
    $deadline = (Get-Date).AddSeconds($seconds)
    while ((Get-Date) -lt $deadline) {
        if (& $check) { return $true }
        Start-Sleep -Milliseconds 500
    }
    return $false
}

function Assert-PortFree([int]$port) {
    $used = Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue |
        Select-Object -First 1
    if ($used) {
        $name = (Get-Process -Id $used.OwningProcess -ErrorAction SilentlyContinue).ProcessName
        Stop-WithError "พอร์ต $port ถูกใช้โดย $name (PID $($used.OwningProcess)) กรุณาปิดโปรแกรมนั้นแล้วลองใหม่"
    }
}

# คำสั่งในหน้าต่างใหม่ใช้ single quote เผื่อชื่อโฟลเดอร์มีช่องว่าง
function Start-Window([string]$title, [string]$folder, [string]$command) {
    $quoted = $folder.Replace("'", "''")
    $line = "`$Host.UI.RawUI.WindowTitle = '$title'; Set-Location -LiteralPath '$quoted'; $command"
    $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($line))
    Start-Process powershell.exe -ArgumentList '-NoProfile', '-NoExit', '-EncodedCommand', $encoded
}

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) { Stop-WithError 'ไม่พบ Docker กรุณาติดตั้ง Docker Desktop' }
if (-not (Get-Command npm.cmd -ErrorAction SilentlyContinue)) { Stop-WithError 'ไม่พบ Node.js กรุณาติดตั้งก่อน' }
foreach ($needed in $python, (Join-Path $backend '.env'), (Join-Path $frontend 'node_modules')) {
    if (-not (Test-Path -LiteralPath $needed)) {
        Stop-WithError "ไม่พบ $needed กรุณาทำขั้นตอนติดตั้งครั้งแรกใน README.md ก่อน"
    }
}

Write-Host '1/4 ฐานข้อมูลและ Redis'
docker info --format '{{.ServerVersion}}' | Out-Null
if ($LASTEXITCODE -ne 0) { Stop-WithError 'Docker ยังไม่ทำงาน กรุณาเปิด Docker Desktop รอจนพร้อม แล้วลองใหม่' }
$compose = Join-Path $root 'docker-compose.yml'
docker compose --progress quiet -f $compose up -d
if ($LASTEXITCODE -ne 0) { Stop-WithError 'เปิดฐานข้อมูลหรือ Redis ไม่ได้ ดูข้อความด้านบน' }
$ready = Wait-Until {
    docker compose -f $compose exec -T db pg_isready -q -h 127.0.0.1 -U judge
    if ($LASTEXITCODE -ne 0) { return $false }
    (docker compose -f $compose exec -T redis redis-cli ping) -eq 'PONG'
} 60
if (-not $ready) { Stop-WithError 'ฐานข้อมูลหรือ Redis ไม่พร้อมภายใน 60 วินาที ดูรายละเอียดด้วย docker compose logs' }

Push-Location $backend
$revision = & $python -m alembic current
$failed = $LASTEXITCODE -ne 0
Pop-Location
if ($failed) { Stop-WithError 'อ่านเวอร์ชันของฐานข้อมูลไม่ได้ ดูข้อความด้านบน' }
if ("$revision" -notlike '*(head)*') {
    Stop-WithError 'โครงสร้างฐานข้อมูลยังไม่ล่าสุด สำรองข้อมูลแล้วรัน .\.venv\Scripts\python -m alembic upgrade head ในโฟลเดอร์ backend'
}

Write-Host '2/4 Backend'
if (Test-Url $apiUrl) {
    Write-Host '    เปิดอยู่แล้ว'
} else {
    Assert-PortFree 8000
    Start-Window 'Online Judge - Backend' $backend '.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload'
    if (-not (Wait-Until { Test-Url $apiUrl } 60)) { Stop-WithError 'Backend ไม่พร้อมภายใน 60 วินาที ดูข้อความในหน้าต่าง Online Judge - Backend' }
}

Write-Host '3/4 หน้าเว็บ'
# ตรวจผ่าน proxy จึงรู้ด้วยว่าหน้าเว็บคุยกับ backend ได้
if (Test-Url "$webUrl/api/health") {
    Write-Host '    เปิดอยู่แล้ว'
} else {
    Assert-PortFree 5173
    Start-Window 'Online Judge - Web' $frontend 'npm.cmd run dev'
    if (-not (Wait-Until { Test-Url "$webUrl/api/health" } 60)) { Stop-WithError 'หน้าเว็บไม่พร้อมภายใน 60 วินาที ดูข้อความในหน้าต่าง Online Judge - Web' }
}

Write-Host '4/4 ตัวตรวจโค้ด'
# ตัวตรวจประกาศตัวใน Redis ทุก 5 วินาที
function Test-Worker {
    $found = docker compose -f $compose exec -T redis redis-cli --scan --pattern 'judge:worker:*'
    # ชื่อมีหมายเลข process อยู่ ตัวที่เพิ่งถูกปิดยังค้างใน Redis อีกครู่หนึ่ง จึงต้องดูว่ายังทำงานจริง
    return [bool]($found | Where-Object {
        $_ -notmatch "^judge:worker:$([regex]::Escape($env:COMPUTERNAME))-(\d+)-" -or (Get-Process -Id $Matches[1] -ErrorAction SilentlyContinue)
    })
}
$judging = Test-Worker
if ($judging) {
    Write-Host '    เปิดอยู่แล้ว'
} else {
    # ครั้งแรกหรือหลังแก้ไฟล์ใน sandbox ต้องสร้าง image ก่อน ใช้อินเทอร์เน็ตและเวลาหลายนาที
    Push-Location $backend
    & $python -m worker.images | ForEach-Object { Write-Host "    $_" }
    $built = $LASTEXITCODE -eq 0
    Pop-Location
    if ($built) {
        Start-Window 'Online Judge - Worker' $backend '.\.venv\Scripts\python.exe -m worker'
        $judging = Wait-Until { Test-Worker } 60
    }
}

Write-Host "พร้อมใช้งานที่ $webUrl" -ForegroundColor Green
if (-not $judging) {
    Write-Host 'แต่ตัวตรวจโค้ดยังไม่ทำงาน ใช้หน้าเว็บได้ตามปกติ งานที่ส่งจะรอในคิว ดูข้อความด้านบนหรือในหน้าต่าง Online Judge - Worker' -ForegroundColor Yellow
}
Write-Host 'ปิดระบบด้วย Ctrl+C ในหน้าต่าง Backend, Web และ Worker'
if (-not $NoBrowser) { Start-Process $webUrl }
