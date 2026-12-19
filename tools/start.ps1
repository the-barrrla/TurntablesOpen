# Запуск сайта одной кнопкой (его вызывает «Запустить.bat», а в готовом архиве — Turntables.exe).
# В архиве рядом лежит свой Python с библиотеками (папка python): тогда ничего не ищется и не ставится.
# Находит Python 3.10+ или предлагает поставить Python 3.13, создаёт окружение .venv, ставит библиотеки
# из requirements.txt (только когда список поменялся), запускает сайт и открывает его в браузере.
# Сайт видят и телефоны, планшеты, телевизор из той же сети Wi-Fi; только этот компьютер — DND_HOST=127.0.0.1.
# При запуске, если есть интернет, смотрит на GitHub, не вышла ли новая версия, и предлагает обновиться;
# DND_NO_UPDATE_CHECK=1 — не проверять.
# Окно — это и есть сайт: закроете окно — сайт остановится. Кнопка «Перезапустить сайт» у Мастера выключает сайт,
# а окно снова проверяет обновления и запускает его.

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
$RestartCode = 75                 # с этим кодом сайт выходит по кнопке «Перезапустить сайт» (RESTART_EXIT_CODE в app.py)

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

# ---------- обновления ----------
# Готовый архив (Turntables.exe) сверяет свой файл VERSION с последним выпуском на GitHub и по согласию сам скачивает
# новый архив и заменяет файлы программы. Папку data (герои, карты, картинки) не трогает.
# Копия из git (Запустить.bat в клоне) обновляется через git pull. Без интернета проверка молча пропускается.
# Откуда брать выпуски (владелец/репозиторий на GitHub), архиву при сборке пишет tools/build_release.py в файл UPDATE_REPO.
$RepoFile = Join-Path $Root 'UPDATE_REPO'
$Repo = if (Test-Path -LiteralPath $RepoFile) { (Get-Content -LiteralPath $RepoFile -Raw).Trim() } else { '' }
$ReleaseApi = if ($env:DND_UPDATE_API) { $env:DND_UPDATE_API } elseif ($Repo) { "https://api.github.com/repos/$Repo/releases/latest" } else { '' }
$UpdateDir = Join-Path $Root '.update'
$UpdateBroken = Join-Path $UpdateDir 'ПРОЧТИТЕ.txt'     # пометка: обновление сорвалось, старые файлы лежат в .update\<дата>\old
$KeepOnUpdate = 'data', '.update', '.venv', '.git'
$VersionFile = Join-Path $Root 'VERSION'
$MyVersion = if (Test-Path -LiteralPath $VersionFile) { (Get-Content -LiteralPath $VersionFile -Raw).Trim() } else { '' }

# номер выпуска: «4» → «версия 4»; старые выпуски-даты: 2026.12.18.2 → «версия от 18.12.2026, выпуск 2»
function Format-Version([string]$V) {
    if ($V -match '^\d+$') { return "версия $V" }
    if ($V -match '^(\d{4})\.(\d{2})\.(\d{2})(?:\.(\d+))?$') {
        $text = "версия от $($Matches[3]).$($Matches[2]).$($Matches[1])"
        if ($Matches[4]) { $text += ", выпуск $($Matches[4])" }
        return $text
    }
    return $V
}

function ConvertTo-Version([string]$V) {
    $V = $V.Trim() -replace '^v', ''
    if ($V -match '^\d+$') { $V = "$V.0" }      # номер выпуска «4» сравнивается как 4.0
    try { return [version]$V } catch { return $null }
}

function Get-LatestRelease {
    if (-not $ReleaseApi) { return $null }
    try {
        [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
        return Invoke-RestMethod -Uri $ReleaseApi -TimeoutSec 6 -UseBasicParsing -UserAgent 'Turntables' -Headers @{ Accept = 'application/vnd.github+json' }
    } catch { return $null }
}

# пункты списка из раздела «Что нового» в описании выпуска: до следующего заголовка или до конца списка
function Get-WhatsNew([string]$Body) {
    $lines = @()
    $inside = $false
    foreach ($line in ("$Body" -split "`r?`n")) {
        if ($line -match '^\s*#+\s*Что нового') { $inside = $true; continue }
        if (-not $inside) { continue }
        if ($line -match '^\s*#') { break }
        if ($line -match '^\s*[-*•]\s+(.+)$') { $lines += '• ' + $Matches[1].Trim() }
        elseif ($line.Trim() -and $lines) { break }
    }
    return @($lines | Select-Object -First 8)
}

function Save-Download([string]$Link, [string]$File, [long]$Size) {
    $request = [Net.HttpWebRequest]::Create($Link)
    $request.UserAgent = 'Turntables'
    $request.Timeout = 30000
    $request.ReadWriteTimeout = 60000
    $response = $request.GetResponse()
    $total = if ($response.ContentLength -gt 0) { $response.ContentLength } else { $Size }
    $in = $response.GetResponseStream()
    $out = [IO.File]::Create($File)
    $buffer = New-Object byte[] (1MB)
    $done = 0
    $shown = -1
    try {
        while (($n = $in.Read($buffer, 0, $buffer.Length)) -gt 0) {
            $out.Write($buffer, 0, $n)
            $done += $n
            $percent = if ($total -gt 0) { [int][math]::Floor(100 * $done / $total) } else { 0 }
            if ($percent -ne $shown) {
                Write-Host ("`r   Скачано {0}% — {1} из {2} МБ   " -f $percent, [int]($done / 1MB), [int]($total / 1MB)) -NoNewline -ForegroundColor Cyan
                $shown = $percent
            }
        }
    } finally { $out.Close(); $in.Close(); $response.Close() }
    Write-Host ''
}

# перенос целиком или никак: Move-Item, когда папку не переименовать (в ней открыт файл), переносит её по файлам
# и бросает на полпути — откат о таком не узнает
function Move-Whole([string]$From, [string]$To) {
    if ([IO.Directory]::Exists($From)) { [IO.Directory]::Move($From, $To) } else { [IO.File]::Move($From, $To) }
}

# после замены файлов — запуск уже нового start.ps1
function Restart-Updated([string]$Version) {
    $env:DND_JUST_UPDATED = if ($Version) { $Version } else { '1' }
    $shell = (Get-Process -Id $PID).Path
    & $shell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $Root 'tools\start.ps1')
    exit $LASTEXITCODE
}

function Update-Portable {
    $release = Get-LatestRelease
    if (-not $release -or -not $release.tag_name) { return }
    $new = ("$($release.tag_name)" -replace '^v', '').Trim()
    $newVersion = ConvertTo-Version $new
    $haveVersion = ConvertTo-Version $MyVersion      # не $myVersion: в PowerShell это та же переменная, что $MyVersion
    if (-not $newVersion -or ($haveVersion -and $newVersion -le $haveVersion)) { return }
    $asset = @($release.assets | Where-Object { $_.name -like '*.zip' }) | Select-Object -First 1
    if (-not $asset) { return }

    $lines = @()
    if ($MyVersion) { $lines += "У вас $(Format-Version $MyVersion), на GitHub вышла $(Format-Version $new)." }
    else { $lines += "На GitHub вышла $(Format-Version $new)." }
    $news = Get-WhatsNew $release.body
    if ($news) { $lines += ''; $lines += 'Что нового:'; $lines += $news }
    $lines += ''
    $lines += "Могу сам скачать её (около $([math]::Ceiling($asset.size / 1MB)) МБ) и обновить сайт."
    $lines += 'Герои, карты, картинки и всё остальное в папке data останутся как есть.'
    $answer = Ask 'ЕСТЬ ОБНОВЛЕНИЕ' $lines 'Enter — обновить,   Н и Enter — не сейчас:'
    if ($answer -match '^\s*[nNнН]') {
        Say 'Хорошо, запускаю эту версию. Спрошу снова при следующем запуске.'
        return
    }

    # У каждого обновления своя папка в .update. После прошлого обновления там лежит старый Turntables.exe, а он
    # работает, пока открыто это окно (оно и есть он), и не удаляется: при обновлении кнопкой «Перезапустить сайт»
    # стирать .update целиком нельзя — «Отказано в доступе». Что удаётся, стираем, остальное уберёт следующий запуск.
    try { Remove-Item -LiteralPath $UpdateDir -Recurse -Force -ErrorAction SilentlyContinue } catch {}
    $work = Join-Path $UpdateDir (Get-Date -Format 'yyyyMMdd-HHmmss')
    $old = Join-Path $work 'old'
    $moved = @()      # что из старой версии уже убрано в .update\…\old
    $placed = @()     # что из новой уже стоит на месте
    $swapping = $false
    try {
        New-Item -ItemType Directory -Path $work -Force | Out-Null
        $zip = Join-Path $work $asset.name
        Say "Скачиваю $($asset.name)…" 'Cyan'
        Save-Download $asset.browser_download_url $zip $asset.size
        if ((Get-Item -LiteralPath $zip).Length -ne $asset.size) { throw 'архив скачался не целиком' }
        if ("$($asset.digest)" -match '^sha256:([0-9a-fA-F]{64})$') {
            $expected = $Matches[1].ToUpper()
            if ((Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash -ne $expected) { throw 'архив повреждён: контрольная сумма не совпала с GitHub' }
        }

        Say 'Распаковываю…' 'Cyan'
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        $unpacked = Join-Path $work 'new'
        [IO.Compression.ZipFile]::ExtractToDirectory($zip, $unpacked)
        Remove-Item -LiteralPath $zip -Force
        $top = @(Get-ChildItem -LiteralPath $unpacked -Force)
        $source = if ($top.Count -eq 1 -and $top[0].PSIsContainer) { $top[0].FullName } else { $unpacked }
        foreach ($need in 'VERSION', 'app.py', 'tools\start.ps1', 'python\python.exe', 'Turntables.exe') {
            if (-not (Test-Path -LiteralPath (Join-Path $source $need))) { throw "в архиве нет $need" }
        }

        # старое — в .update\<дата>\old, новое — на его место; работающий Turntables.exe Windows переносить разрешает
        Say 'Заменяю файлы программы…' 'Cyan'
        $swapping = $true
        New-Item -ItemType Directory -Path $old -Force | Out-Null
        foreach ($item in Get-ChildItem -LiteralPath $source -Force) {
            if ($item.Name -in $KeepOnUpdate) { continue }
            $target = Join-Path $Root $item.Name
            if (Test-Path -LiteralPath $target) {
                Move-Whole $target (Join-Path $old $item.Name)
                $moved += $item.Name
            }
            Move-Whole $item.FullName $target
            $placed += $item.Name
        }
    } catch {
        $why = if ($_.Exception.InnerException) { $_.Exception.InnerException.Message } else { $_.Exception.Message }
        $restored = $true
        foreach ($name in $placed) { Remove-Item -LiteralPath (Join-Path $Root $name) -Recurse -Force -ErrorAction SilentlyContinue }
        foreach ($name in $moved) {
            try { Move-Whole (Join-Path $old $name) (Join-Path $Root $name) } catch { $restored = $false }
        }
        Write-Host ''
        Say "Обновить не вышло: $why" 'Red'
        if ($swapping) { Say 'Похоже, какой-то файл сайта открыт в другой программе. Закройте окна с папкой сайта и запустите его снова.' 'Yellow' }
        if (-not $restored) {
            # без старых файлов сайт не запустится: оставляем их в .update\<дата>\old с пометкой, чтобы следующий запуск их не стёр
            $help = "Не все старые файлы удалось вернуть на место: они лежат в папке $old.`r`n" +
                    "Перенесите их оттуда обратно в $Root (папку data не трогайте), потом удалите папку $UpdateDir.`r`n" +
                    "Или скачайте архив заново: https://github.com/$Repo/releases/latest"
            Set-Content -LiteralPath $UpdateBroken -Value $help -Encoding UTF8 -ErrorAction SilentlyContinue
            Stop-WithError $help
        }
        Remove-Item -LiteralPath $UpdateDir -Recurse -Force -ErrorAction SilentlyContinue
        Say 'Сайт запустится в прежней версии. Новую можно скачать и вручную:' 'Yellow'
        Say "   https://github.com/$Repo/releases/latest" 'Yellow'
        return
    }
    # старый Turntables.exe ещё работает и не удалится — его уберёт следующий запуск
    Remove-Item -LiteralPath $UpdateDir -Recurse -Force -ErrorAction SilentlyContinue
    Say "Готово: сайт обновлён, теперь у вас $(Format-Version $new)." 'Green'
    Restart-Updated $new
}

function Update-Git {
    if (-not (Test-Path -LiteralPath (Join-Path $Root '.git'))) { return }
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) { return }
    $ErrorActionPreference = 'Continue'          # git пишет ошибки в stderr — это не повод останавливать запуск
    & git -C $Root -c http.lowSpeedLimit=1000 -c http.lowSpeedTime=10 fetch --quiet 2>$null
    if ($LASTEXITCODE -ne 0) { return }
    $behind = "$(& git -C $Root rev-list --count 'HEAD..@{u}' 2>$null)".Trim()
    if ($LASTEXITCODE -ne 0 -or $behind -notmatch '^\d+$' -or [int]$behind -eq 0) { return }
    $last = "$(& git -C $Root log -1 --format=%s '@{u}' 2>$null)".Trim()
    $answer = Ask 'ЕСТЬ ОБНОВЛЕНИЕ' @(
        "На GitHub есть новые изменения сайта: $behind.",
        "Последнее: $last",
        '',
        'Могу скачать их сам (git pull). Папка data останется как есть.') 'Enter — обновить,   Н и Enter — не сейчас:'
    if ($answer -match '^\s*[nNнН]') {
        Say 'Хорошо, запускаю эту версию. Спрошу снова при следующем запуске.'
        return
    }
    & git -C $Root pull --ff-only --quiet
    if ($LASTEXITCODE -ne 0) {
        Say 'Обновить не вышло: в папке есть свои правки или ветка разошлась с GitHub. Сайт запустится как есть.' 'Yellow'
        return
    }
    Say 'Готово: сайт обновлён.' 'Green'
    Restart-Updated ''
}

# при запуске и при перезапуске кнопкой Мастера
function Invoke-UpdateCheck {
    if (Test-Path -LiteralPath $UpdateBroken) { return }
    if ($env:DND_JUST_UPDATED -or $env:DND_NO_UPDATE_CHECK -match '^(1|true|yes|on|да)$') { return }
    if ($Portable) { Update-Portable } else { Update-Git }
}

Say ''
Say '   Turntables' 'Yellow'
if ($MyVersion) { Say "   $(Format-Version $MyVersion)" 'DarkGray' }

if (Test-Port) {
    Say "Порт $Port уже занят: похоже, сайт уже запущен в другом окне. Открываю $Url" 'Yellow'
    if (-not $env:DND_NO_BROWSER) { Start-Process $Url }
    Start-Sleep -Seconds 3
    exit 0
}

$updateStuck = Test-Path -LiteralPath $UpdateBroken
if ($updateStuck) {
    Say "Прошлое обновление сорвалось: старые файлы сайта лежат в папке $UpdateDir — что делать, написано в $UpdateBroken" 'Red'
} elseif (Test-Path -LiteralPath $UpdateDir) {
    Remove-Item -LiteralPath $UpdateDir -Recurse -Force -ErrorAction SilentlyContinue      # остатки прошлого обновления (старый Turntables.exe)
}
Invoke-UpdateCheck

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
    # свежая установка: окно «Что нового» не нужно, пока сайт не обновится (turntables/updates.py)
    New-Item -ItemType Directory -Force -Path $data | Out-Null
    Set-Content -LiteralPath (Join-Path $data 'updates_state.json') -Value '{"fresh": true}' -Encoding ascii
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

# Кнопка «Перезапустить сайт» у Мастера (маршрут /admin/restart в app.py) видна, только когда сайт запущен отсюда:
# сайт выходит с кодом $RestartCode, окно проверяет обновления и запускает его снова, открытые страницы обновятся сами.
$env:DND_ALLOW_RESTART = '1'
while ($true) {
    & $VenvPy (Join-Path $Root 'app.py')
    if ($LASTEXITCODE -ne $RestartCode) { break }
    Say ''
    Say 'Мастер перезапускает сайт…' 'Cyan'
    $env:DND_NO_BROWSER = '1'          # страница уже открыта и обновится сама
    $env:DND_JUST_UPDATED = $null      # после перезапуска обновления проверяются снова
    Invoke-UpdateCheck
    Say "Запускаю сайт снова: $Url" 'Green'
}
Say ''
Say 'Сайт остановлен.' 'Yellow'
Read-Host 'Нажмите Enter, чтобы закрыть окно' | Out-Null
