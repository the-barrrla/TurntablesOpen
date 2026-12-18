# Запуск сайта одной кнопкой (его вызывает «Запустить.bat», а в готовом архиве — Turntables.exe).
# В архиве рядом лежит свой Python с библиотеками (папка python): тогда ничего не ищется и не ставится.
# Находит Python 3.10+ или предлагает поставить Python 3.13, создаёт окружение .venv, ставит библиотеки
# из requirements.txt (только когда список поменялся), запускает сайт и открывает его в браузере.
# Сайт видят и телефоны, планшеты, телевизор из той же сети Wi-Fi; только этот компьютер — DND_HOST=127.0.0.1.
# Окно — это и есть сайт: закроете окно — сайт остановится.

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch {}
$Root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $Root
try { $Host.UI.RawUI.WindowTitle = 'Turntables' } catch {}

$MinVersion = [version]'3.10'
$PyVersion = '3.13.17'            # запасной установщик с python.org, если нет winget
$Port = if ($env:DND_PORT) { [int]$env:DND_PORT } else { 5000 }
$Scheme = if ($env:DND_HTTPS -match '^(1|true|yes|on|да)$') { 'https' } else { 'http' }
$Url = "${Scheme}://127.0.0.1:$Port"
$VenvPy = Join-Path $Root '.venv\Scripts\python.exe'
$Portable = Test-Path -LiteralPath (Join-Path $Root 'python\python.exe')
if ($Portable) { $VenvPy = Join-Path $Root 'python\python.exe' }
$env:PYTHONUTF8 = '1'

function Say([string]$Text, [string]$Color = 'Gray') { Write-Host $Text -ForegroundColor $Color }

# Вопрос, который нельзя пропустить глазами: жёлтая плашка, пояснение и ответ на отдельной строке
function Ask([string]$Title, [string[]]$Lines, [string]$Prompt) {
    Write-Host ''
    Write-Host ''
    Write-Host "   $Title   " -ForegroundColor Black -BackgroundColor Yellow
    Write-Host ''
    foreach ($line in $Lines) { Write-Host "   $line" -ForegroundColor White }
    Write-Host ''
    Write-Host "   $Prompt " -ForegroundColor Yellow -NoNewline
    $reply = Read-Host
    Write-Host ''
    return $reply
}

function Stop-WithError([string]$Text) {
    Say ''
    Say $Text 'Red'
    Read-Host 'Нажмите Enter, чтобы закрыть окно' | Out-Null
    exit 1
}

function Test-Python([string]$Exe, [string[]]$Pre = @()) {
    try {
        $out = & $Exe @Pre -c "import sys; print('%d.%d' % sys.version_info[:2])" 2>$null
        return ($LASTEXITCODE -eq 0 -and $out -and [version]"$out".Trim() -ge $MinVersion)
    } catch { return $false }
}

function Find-Python {
    $list = @()
    if (Get-Command py -ErrorAction SilentlyContinue) { $list += , @('py', @('-3.13')); $list += , @('py', @('-3')) }
    foreach ($name in 'python', 'python3') {
        if (Get-Command $name -ErrorAction SilentlyContinue) { $list += , @($name, @()) }
    }
    # только что установленный Python ещё не виден в PATH этого окна — смотрим обычные папки установки
    foreach ($pattern in "$env:LOCALAPPDATA\Programs\Python\Python3*\python.exe", "$env:ProgramFiles\Python3*\python.exe",
                         "$env:SystemDrive\Python3*\python.exe") {
        Get-ChildItem -Path $pattern -ErrorAction SilentlyContinue | Sort-Object FullName -Descending |
            ForEach-Object { $list += , @($_.FullName, @()) }
    }
    foreach ($c in $list) {
        if (Test-Python $c[0] $c[1]) { return , $c }
    }
    return $null
}

function Install-Python {
    $answer = Ask 'НУЖЕН PYTHON: установить?' @(
        'На компьютере нет Python 3.10 или новее, а сайт работает на нём.',
        'Могу поставить Python 3.13 только для вашей учётной записи:',
        'права администратора не нужны, скачать надо около 30 МБ.') 'Enter — установить,   Н и Enter — не надо:'
    if ($answer -match '^\s*[nNнН]') { Stop-WithError 'Поставьте Python 3.10+ с https://www.python.org/downloads/ и запустите этот файл ещё раз.' }

    if (Get-Command winget -ErrorAction SilentlyContinue) {
        Say 'Ставлю Python через winget…' 'Cyan'
        & winget install --id Python.Python.3.13 -e --scope user --silent --accept-package-agreements --accept-source-agreements
        $env:Path = [Environment]::GetEnvironmentVariable('Path', 'User') + ';' + [Environment]::GetEnvironmentVariable('Path', 'Machine')
        if (Find-Python) { return }
        Say 'Через winget не вышло, скачиваю установщик с python.org.' 'Yellow'
    }

    $arch = if ($env:PROCESSOR_ARCHITECTURE -eq 'ARM64') { 'arm64' } else { 'amd64' }
    $file = Join-Path $env:TEMP "python-$PyVersion-$arch.exe"
    $link = "https://www.python.org/ftp/python/$PyVersion/python-$PyVersion-$arch.exe"
    Say "Скачиваю $link" 'Cyan'
    try {
        [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
        Invoke-WebRequest -Uri $link -OutFile $file -UseBasicParsing
    } catch { Stop-WithError "Не удалось скачать Python: $($_.Exception.Message)`nПроверьте интернет или поставьте Python вручную с https://www.python.org/downloads/" }
    $sign = Get-AuthenticodeSignature -FilePath $file
    if ($sign.Status -ne 'Valid' -or $sign.SignerCertificate.Subject -notmatch 'Python Software Foundation') {
        Remove-Item -LiteralPath $file -Force -ErrorAction SilentlyContinue
        Stop-WithError 'У скачанного установщика нет подписи Python Software Foundation — запускать его не буду.'
    }
    Say 'Ставлю Python, это займёт минуту…' 'Cyan'
    $p = Start-Process -FilePath $file -Wait -PassThru -ArgumentList '/quiet', 'InstallAllUsers=0', 'PrependPath=1', 'Include_launcher=1', 'Include_test=0'
    Remove-Item -LiteralPath $file -Force -ErrorAction SilentlyContinue
    if ($p.ExitCode -ne 0) { Stop-WithError "Установщик Python завершился с кодом $($p.ExitCode)." }
    $env:Path = [Environment]::GetEnvironmentVariable('Path', 'User') + ';' + [Environment]::GetEnvironmentVariable('Path', 'Machine')
}

function Test-Port {
    $client = New-Object Net.Sockets.TcpClient
    try { $client.Connect('127.0.0.1', $Port); return $true } catch { return $false } finally { $client.Close() }
}

Say ''
Say '   Turntables' 'Yellow'

if (Test-Port) {
    Say "Порт $Port уже занят: похоже, сайт уже запущен в другом окне. Открываю $Url" 'Yellow'
    if (-not $env:DND_NO_BROWSER) { Start-Process $Url }
    Start-Sleep -Seconds 3
    exit 0
}

if (-not $Portable) {
# ---------- окружение .venv ----------
if ((Test-Path -LiteralPath $VenvPy) -and -not (Test-Python $VenvPy)) {
    Say 'Окружение .venv не работает (например, папку перенесли с другого компьютера): создаю заново.' 'Yellow'
    Remove-Item -LiteralPath (Join-Path $Root '.venv') -Recurse -Force
}
if (-not (Test-Path -LiteralPath $VenvPy)) {
    $py = Find-Python
    if (-not $py) {
        Install-Python
        $py = Find-Python
        if (-not $py) { Stop-WithError 'Python поставлен, но не найден. Закройте окно и запустите этот файл ещё раз.' }
    }
    Say 'Создаю окружение .venv (один раз)…' 'Cyan'
    $pre = $py[1]
    & $py[0] @pre -m venv .venv
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $VenvPy)) { Stop-WithError 'Не удалось создать окружение .venv.' }
}

# ---------- библиотеки ----------
$req = Join-Path $Root 'requirements.txt'
$stamp = Join-Path $Root '.venv\requirements.installed'
$sha = [Security.Cryptography.SHA256]::Create()
$hash = [BitConverter]::ToString($sha.ComputeHash([IO.File]::ReadAllBytes($req))).Replace('-', '')
if (-not (Test-Path -LiteralPath $stamp) -or (Get-Content -LiteralPath $stamp -Raw).Trim() -ne $hash) {
    Say 'Ставлю библиотеки из requirements.txt (нужен интернет, это один раз)…' 'Cyan'
    & $VenvPy -m pip install --disable-pip-version-check -r $req
    if ($LASTEXITCODE -ne 0) { Stop-WithError 'Не удалось поставить библиотеки. Проверьте интернет и запустите этот файл ещё раз.' }
    Set-Content -LiteralPath $stamp -Value $hash
}

}

# ---------- первый запуск: тестовые герои по желанию ----------
$data = if ($env:DND_DATA_DIR) { $env:DND_DATA_DIR } else { Join-Path $Root 'data' }
$firstRun = -not (Test-Path -LiteralPath (Join-Path $data 'wiki.db'))
if ($firstRun) {
    # DND_TEST_DATA=1 — загрузить без вопроса, 0 — не спрашивать
    $answer = if ($env:DND_TEST_DATA) { $env:DND_TEST_DATA } else {
        Ask 'ВОПРОС: загрузить тестовых героев?' @(
            'Сайт запускается впервые, база пустая.',
            'Можно сразу добавить 6 тестовых героев, чтобы посмотреть сайт в деле.',
            'Вход: test_gm (Мастер), test_player1, test_player2 — пароль у всех test1234.',
            'Свой аккаунт — «Регистрация» на странице входа: первый, кто зарегистрируется сам, станет Мастером.',
            'Убрать их потом просто: удалить папку data, и сайт начнёт с чистого листа.') 'Д и Enter — загрузить,   просто Enter — пустая база:'
    }
    if ($answer -match '^\s*[1дДyY]') {
        & $VenvPy (Join-Path $Root 'tools\load_test_data.py')
        if ($LASTEXITCODE -ne 0) { Say 'Тестовые герои не загрузились, сайт запустится с пустой базой.' 'Yellow' }
    }
}

# ---------- запуск ----------
# сайт слушает домашнюю сеть, чтобы зашли телефоны, планшеты и телевизор; DND_HOST=127.0.0.1 — только этот компьютер
if (-not $env:DND_HOST) { $env:DND_HOST = '0.0.0.0' }
$ips = @()
if ($env:DND_HOST -notin '127.0.0.1', 'localhost') {
    # адреса настоящих сетей (Wi-Fi, кабель): у адаптера есть шлюз, адрес домашний; VPN и виртуальные сети — мимо
    $ips = @()
    foreach ($nic in [Net.NetworkInformation.NetworkInterface]::GetAllNetworkInterfaces()) {
        if ($nic.OperationalStatus -ne 'Up' -or $nic.NetworkInterfaceType -in 'Loopback', 'Tunnel') { continue }
        $props = $nic.GetIPProperties()
        if (-not ($props.GatewayAddresses | Where-Object { $_.Address.AddressFamily -eq 'InterNetwork' -and $_.Address.ToString() -ne '0.0.0.0' })) { continue }
        $ips += $props.UnicastAddresses | Where-Object { $_.Address.AddressFamily -eq 'InterNetwork' } | ForEach-Object { $_.Address.ToString() }
    }
    $lan = @($ips | Where-Object { $_ -match '^(10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.)' })
    if ($lan) { $ips = $lan }
    $ips = $ips | ForEach-Object { "${Scheme}://${_}:$Port" }
    if (-not $ips) { $ips = @("${Scheme}://<адрес этого компьютера>:$Port   (его покажет команда ipconfig)") }
}
Say ''
Say "   На этом компьютере:  $Url" 'Green'
if ($ips) {
    Say '   Телефоны, планшеты и телевизор в этой же сети Wi-Fi:' 'Green'
    $ips | ForEach-Object { Say "      $_" 'Green' }
    if ($firstRun) { Say '   Если Windows спросит про брандмауэр — разрешите доступ в частных сетях.' 'Yellow' }
}
Say ''
Say '   Чтобы остановить сайт, закройте это окно.'
Say ''

if (-not $env:DND_NO_BROWSER) {
    # браузер — как только сайт начнёт отвечать
    Start-Job -ArgumentList $Port, $Url -ScriptBlock {
        param($port, $url)
        for ($i = 0; $i -lt 120; $i++) {
            $client = New-Object Net.Sockets.TcpClient
            try { $client.Connect('127.0.0.1', $port); Start-Process $url; return } catch { Start-Sleep -Milliseconds 500 } finally { $client.Close() }
        }
    } | Out-Null
}

& $VenvPy (Join-Path $Root 'app.py')
Say ''
Say 'Сайт остановлен.' 'Yellow'
Read-Host 'Нажмите Enter, чтобы закрыть окно' | Out-Null
