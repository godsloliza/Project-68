# เรียกจากไฟล์ .cmd ของระบบสาธิตและข้อมูลตัวอย่าง ค่าแรกคือชื่อโมดูล
$backend = Join-Path (Split-Path $PSScriptRoot) "backend"
$python = Join-Path $backend ".venv\Scripts\python.exe"
& (Join-Path $PSScriptRoot "thai-font.ps1")
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
if (-not (Test-Path $python)) {
    Write-Host "ยังไม่ได้ติดตั้งระบบ ทำขั้นตอนติดตั้งครั้งแรกใน README.md ก่อน" -ForegroundColor Red
    exit 1
}
Set-Location $backend
& $python -X utf8 -u -m @args
exit $LASTEXITCODE
