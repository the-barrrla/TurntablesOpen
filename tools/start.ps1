# Запуск сайта одной кнопкой (его вызывает «Запустить.bat», а в готовом архиве — Turntables.exe).
# В архиве рядом лежит свой Python с библиотеками (папка python): тогда ничего не ищется и не ставится.
# Находит Python 3.10+ или предлагает поставить Python 3.13, создаёт окружение .venv, ставит библиотеки
# из requirements.txt (только когда список поменялся), запускает сайт и открывает его в браузере.
# Сайт видят и телефоны, планшеты, телевизор из той же сети Wi-Fi; только этот компьютер — DND_HOST=127.0.0.1.
# Если брандмауэр Windows их не пустит, окно предложит открыть доступ (одно окно Windows «Да»).
# Новую версию ищет сам сайт и предлагает Мастеру окошком на сайте; по «Обновить» это окно меняет файлы программы.
# DND_NO_UPDATE_CHECK=1 — не проверять.
# Окно — это и есть сайт: закроете окно — сайт остановится. Кнопка «Перезапустить сайт» у Мастера выключает сайт,
# а окно запускает его снова.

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

# ответы y/n (-match не смотрит на регистр); в русской раскладке те же клавиши дают «н» и «т» — их понимаем так же,
# а «нет» словом — это нет
$Yes = '^\s*(?!нет)[1yдн]'
$No = '^\s*(нет|[nт])'

function Say([string]$Text, [string]$Color = 'Gray') { Write-Host $Text -ForegroundColor $Color }

# Вопрос, который нельзя пропустить глазами: жёлтая плашка, пояснение и ответ y/n на отдельной строке.
# Спрашивает, пока не ответят y или n; $true — y. Ввод кончился (окно без клавиатуры) — считаем n.
function Ask([string]$Title, [string[]]$Lines) {
    Write-Host ''
    Write-Host ''
    Write-Host "   $Title   " -ForegroundColor Black -BackgroundColor Yellow
    Write-Host ''
    foreach ($line in $Lines) { Write-Host "   $line" -ForegroundColor White }
    Write-Host ''
    while ($true) {
        Write-Host '   y/n: ' -ForegroundColor Yellow -NoNewline
        $reply = Read-Host
        if ($null -eq $reply -or $reply -match $No) { Write-Host ''; return $false }
        if ($reply -match $Yes) { Write-Host ''; return $true }
        Write-Host '   Напишите y или n и нажмите Enter.' -ForegroundColor Gray
    }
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
        'права администратора не нужны, скачать надо около 30 МБ.')
    if (-not $answer) { Stop-WithError 'Поставьте Python 3.10+ с https://www.python.org/downloads/ и запустите этот файл ещё раз.' }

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
# Новую версию ищет сам сайт (turntables/site_update.py): раз в 3,5 минуты смотрит последний выпуск на GitHub (архив) или делает
# git fetch (копия из git) и предлагает Мастеру обновиться окошком на сайте. Когда Мастер нажал «Обновить», сайт скачивает
# в .update только изменённые файлы (или, если изменилось почти всё, архив целиком), кладёт рядом .update\ready.json и выходит
# с кодом $RestartCode. Это окно без вопросов меняет файлы программы, удаляет пропавшие в новой версии
# (папку data не трогает) и запускает уже новую версию. Не вышло — пишет data\update_result.json, и сайт покажет Мастеру ошибку.
# Откуда брать выпуски (владелец/репозиторий на GitHub), архиву при сборке пишет tools/build_release.py в файл UPDATE_REPO.
$RepoFile = Join-Path $Root 'UPDATE_REPO'
$Repo = if (Test-Path -LiteralPath $RepoFile) { (Get-Content -LiteralPath $RepoFile -Raw).Trim() } else { '' }
$UpdateDir = Join-Path $Root '.update'
$ReadyFile = Join-Path $UpdateDir 'ready.json'          # согласие Мастера с сайта: что ставить
$UpdateBroken = Join-Path $UpdateDir 'ПРОЧТИТЕ.txt'     # пометка: обновление сорвалось, старые файлы лежат в .update\<дата>\old
$KeepOnUpdate = 'data', '.update', '.venv', '.git'
$VersionFile = Join-Path $Root 'VERSION'
$MyVersion = if (Test-Path -LiteralPath $VersionFile) { (Get-Content -LiteralPath $VersionFile -Raw).Trim() } else { '' }
$data = if ($env:DND_DATA_DIR) { $env:DND_DATA_DIR } else { Join-Path $Root 'data' }

# номер выпуска: «4» → «версия 4», «16.1» → «версия 16.1»; старые выпуски-даты: 2026.12.18.2 → «версия от 18.12.2026, выпуск 2»
function Format-Version([string]$V) {
    if ($V -match '^\d{1,3}(\.\d{1,3}){0,2}$') { return "версия $V" }
    if ($V -match '^(\d{4})\.(\d{2})\.(\d{2})(?:\.(\d+))?$') {
        $text = "версия от $($Matches[3]).$($Matches[2]).$($Matches[1])"
        if ($Matches[4]) { $text += ", выпуск $($Matches[4])" }
        return $text
    }
    return $V
}

# ошибку замены файлов сайт покажет Мастеру окошком (turntables/site_update.py читает и удаляет этот файл)
function Write-UpdateResult([string]$Version, [string]$Why) {
    try {
        New-Item -ItemType Directory -Force -Path $data | Out-Null
        $json = [ordered]@{ ok = $false; version = $Version; why = $Why } | ConvertTo-Json -Compress
        [IO.File]::WriteAllText((Join-Path $data 'update_result.json'), $json, (New-Object Text.UTF8Encoding $false))
    } catch {}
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

# архив уже скачан сайтом и сверен с GitHub (размер, контрольная сумма): распаковать и заменить файлы программы
function Install-Portable($Ready) {
    $new = "$($Ready.version)".Trim()
    $zipName = Split-Path -Leaf "$($Ready.zip)"
    $zipFrom = Join-Path $UpdateDir $zipName
    Say ''
    Say "Ставлю обновление: $(Format-Version $new)…" 'Cyan'

    # У каждого обновления своя папка в .update. После прошлого обновления там лежит старый Turntables.exe, а он
    # работает, пока открыто это окно (оно и есть он), и не удаляется: стирать .update целиком нельзя — «Отказано в доступе».
    # Что удаётся, стираем (и ready.json — чтобы сорвавшееся обновление не повторялось по кругу), остальное уберёт следующий запуск.
    foreach ($item in @(Get-ChildItem -LiteralPath $UpdateDir -Force)) {
        if ($item.Name -eq $zipName) { continue }
        try { Remove-Item -LiteralPath $item.FullName -Recurse -Force -ErrorAction SilentlyContinue } catch {}
    }
    $work = Join-Path $UpdateDir (Get-Date -Format 'yyyyMMdd-HHmmss')
    $old = Join-Path $work 'old'
    $moved = @()      # что из старой версии уже убрано в .update\…\old
    $placed = @()     # что из новой уже стоит на месте
    $swapping = $false
    try {
        if (-not $new -or -not $zipName -or -not (Test-Path -LiteralPath $zipFrom)) { throw 'скачанный архив не найден' }
        if ($Ready.size -and (Get-Item -LiteralPath $zipFrom).Length -ne [long]$Ready.size) { throw 'архив скачался не целиком' }
        New-Item -ItemType Directory -Path $work -Force | Out-Null
        $zip = Join-Path $work $zipName
        Move-Item -LiteralPath $zipFrom -Destination $zip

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
        if ($swapping) {
            Say 'Похоже, какой-то файл сайта открыт в другой программе. Закройте окна с папкой сайта и попробуйте снова.' 'Yellow'
            $why += ' (похоже, какой-то файл сайта открыт в другой программе: закройте окна с папкой сайта и попробуйте снова)'
        }
        Write-UpdateResult $new $why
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

# Обновление по файлам: сайт скачал в .update\delta только новые и изменённые файлы (каждый сверен по CRC32), а в ready.json
# перечислил их и файлы, которых в новой версии нет. Старые копии — в .update\<дата>\old, при ошибке всё возвращается.
function Install-Delta($Ready) {
    $new = "$($Ready.version)".Trim()
    $stage = Join-Path $UpdateDir 'delta'
    Say ''
    Say "Ставлю обновление: $(Format-Version $new) (только изменённые файлы)…" 'Cyan'
    foreach ($item in @(Get-ChildItem -LiteralPath $UpdateDir -Force)) {
        if ($item.Name -eq 'delta') { continue }
        try { Remove-Item -LiteralPath $item.FullName -Recurse -Force -ErrorAction SilentlyContinue } catch {}
    }
    $work = Join-Path $UpdateDir (Get-Date -Format 'yyyyMMdd-HHmmss')
    $old = Join-Path $work 'old'
    $moved = @()      # что из старой версии убрано в .update\…\old (заменённое и удалённое)
    $placed = @()     # что из новой уже стоит на месте
    try {
        $files = @($Ready.files | ForEach-Object { "$_" -replace '/', '\' })
        $gone = @($Ready.delete | ForEach-Object { "$_" -replace '/', '\' })
        if (-not $new -or -not $files) { throw 'список файлов обновления пуст' }
        foreach ($rel in $files + $gone) {
            if ([IO.Path]::IsPathRooted($rel) -or $rel -match '(^|\\)\.\.(\\|$)' -or $rel -match '^(data|\.update|\.venv|\.git)(\\|$)') { throw "странный путь в обновлении: $rel" }
        }
        foreach ($rel in $files) {
            if (-not (Test-Path -LiteralPath (Join-Path $stage $rel) -PathType Leaf)) { throw "в скачанном нет $rel" }
        }
        Say "Заменяю файлы программы: $($files.Count), удаляю: $($gone.Count)…" 'Cyan'
        foreach ($rel in $gone + $files) {
            $target = Join-Path $Root $rel
            if (Test-Path -LiteralPath $target -PathType Leaf) {
                $keep = Join-Path $old $rel
                [void][IO.Directory]::CreateDirectory((Split-Path -Parent $keep))
                [IO.File]::Move($target, $keep)
                $moved += $rel
            }
        }
        foreach ($rel in $files) {
            $target = Join-Path $Root $rel
            [void][IO.Directory]::CreateDirectory((Split-Path -Parent $target))
            [IO.File]::Move((Join-Path $stage $rel), $target)
            $placed += $rel
        }
    } catch {
        $why = if ($_.Exception.InnerException) { $_.Exception.InnerException.Message } else { $_.Exception.Message }
        $restored = $true
        foreach ($rel in $placed) { Remove-Item -LiteralPath (Join-Path $Root $rel) -Force -ErrorAction SilentlyContinue }
        foreach ($rel in $moved) {
            try { [IO.File]::Move((Join-Path $old $rel), (Join-Path $Root $rel)) } catch { $restored = $false }
        }
        Write-Host ''
        Say "Обновить не вышло: $why" 'Red'
        if ($moved) {
            Say 'Похоже, какой-то файл сайта открыт в другой программе. Закройте окна с папкой сайта и попробуйте снова.' 'Yellow'
            $why += ' (похоже, какой-то файл сайта открыт в другой программе: закройте окна с папкой сайта и попробуйте снова)'
        }
        Write-UpdateResult $new $why
        if (-not $restored) {
            $help = "Не все старые файлы удалось вернуть на место: они лежат в папке $old (с теми же вложенными папками).`r`n" +
                    "Перенесите их оттуда обратно в $Root, потом удалите папку $UpdateDir.`r`n" +
                    "Или скачайте архив заново: https://github.com/$Repo/releases/latest"
            Set-Content -LiteralPath $UpdateBroken -Value $help -Encoding UTF8 -ErrorAction SilentlyContinue
            Stop-WithError $help
        }
        Remove-Item -LiteralPath $UpdateDir -Recurse -Force -ErrorAction SilentlyContinue
        Say 'Сайт запустится в прежней версии.' 'Yellow'
        return
    }
    Remove-Item -LiteralPath $UpdateDir -Recurse -Force -ErrorAction SilentlyContinue
    Say "Готово: сайт обновлён, теперь у вас $(Format-Version $new)." 'Green'
    Restart-Updated $new
}

function Install-Git {
    Remove-Item -LiteralPath $UpdateDir -Recurse -Force -ErrorAction SilentlyContinue
    $ErrorActionPreference = 'Continue'          # git пишет ошибки в stderr — это не повод останавливать запуск
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) { Write-UpdateResult '' 'не найден git'; return }
    Say ''
    Say 'Скачиваю изменения сайта (git pull)…' 'Cyan'
    & git -C $Root pull --ff-only --quiet
    if ($LASTEXITCODE -ne 0) {
        $why = 'в папке есть свои правки или ветка разошлась с GitHub'
        Say "Обновить не вышло: $why. Сайт запустится как есть." 'Yellow'
        Write-UpdateResult '' $why
        return
    }
    Say 'Готово: сайт обновлён.' 'Green'
    Restart-Updated ''
}

# Мастер нажал на сайте «Обновить»: при перезапуске (и при запуске, если окно тогда закрыли) ставим без вопросов
function Install-Ready {
    if (-not (Test-Path -LiteralPath $ReadyFile)) { return }
    $ready = $null
    try { $ready = Get-Content -LiteralPath $ReadyFile -Raw -Encoding UTF8 | ConvertFrom-Json } catch {}
    if ($ready -and $ready.kind -eq 'git' -and -not $Portable) { Install-Git; return }
    if ($ready -and $ready.kind -eq 'portable' -and $Portable) { Install-Portable $ready; return }
    if ($ready -and $ready.kind -eq 'delta' -and $Portable) { Install-Delta $ready; return }
    Remove-Item -LiteralPath $ReadyFile -Force -ErrorAction SilentlyContinue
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

if (Test-Path -LiteralPath $UpdateBroken) {
    Say "Прошлое обновление сорвалось: старые файлы сайта лежат в папке $UpdateDir — что делать, написано в $UpdateBroken" 'Red'
} elseif (Test-Path -LiteralPath $ReadyFile) {
    Install-Ready      # Мастер нажал «Обновить», а окно закрыли раньше, чем новая версия встала
} elseif (Test-Path -LiteralPath $UpdateDir) {
    Remove-Item -LiteralPath $UpdateDir -Recurse -Force -ErrorAction SilentlyContinue      # остатки прошлого обновления (старый Turntables.exe)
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
$firstRun = -not (Test-Path -LiteralPath (Join-Path $data 'wiki.db'))
if ($firstRun) {
    # свежая установка: окно «Что нового» не нужно, пока сайт не обновится (turntables/updates.py)
    New-Item -ItemType Directory -Force -Path $data | Out-Null
    Set-Content -LiteralPath (Join-Path $data 'updates_state.json') -Value '{"fresh": true}' -Encoding ascii
    # DND_TEST_DATA=1 — загрузить без вопроса, 0 — не спрашивать
    $answer = if ($env:DND_TEST_DATA) { $env:DND_TEST_DATA -match $Yes } else {
        Ask 'ВОПРОС: загрузить тестовых героев?' @(
            'Сайт запускается впервые, база пустая.',
            'Можно сразу добавить 6 тестовых героев, чтобы посмотреть сайт в деле.',
            'Вход: test_gm (Мастер), test_player1, test_player2 — пароль у всех test1234.',
            'Свой аккаунт — «Регистрация» на странице входа: первый, кто зарегистрируется сам, станет Мастером.',
            'Убрать их потом просто: удалить папку data, и сайт начнёт с чистого листа.')
    }
    if ($answer) {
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
    $found = @()
    foreach ($nic in [Net.NetworkInformation.NetworkInterface]::GetAllNetworkInterfaces()) {
        if ($nic.OperationalStatus -ne 'Up' -or $nic.NetworkInterfaceType -in 'Loopback', 'Tunnel') { continue }
        $props = $nic.GetIPProperties()
        if (-not ($props.GatewayAddresses | Where-Object { $_.Address.AddressFamily -eq 'InterNetwork' -and $_.Address.ToString() -ne '0.0.0.0' })) { continue }
        $found += $props.UnicastAddresses | Where-Object { $_.Address.AddressFamily -eq 'InterNetwork' } |
            ForEach-Object { [pscustomobject]@{ Alias = $nic.Name; Ip = $_.Address.ToString() } }
    }
    $lan = @($found | Where-Object { $_.Ip -match '^(10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.)' })
    if ($lan) { $found = $lan }
    $lanNames = @($found | ForEach-Object { $_.Alias } | Select-Object -Unique)
    $ips = $found | ForEach-Object { "${Scheme}://$($_.Ip):$Port" }
    if (-not $ips) { $ips = @("${Scheme}://<адрес этого компьютера>:$Port   (его покажет команда ipconfig)") }
}

# ---------- брандмауэр: пустит ли Windows телефоны ----------
# Сеть, которую Windows считает общественной, закрыта для сайта, пока у его Python нет разрешения именно для неё,
# а запрет (его ставит окно Windows, если отказаться или отметить не ту сеть) сильнее любого разрешения.
# Тогда окно предлагает открыть доступ: одно окно Windows «Разрешить изменения?», правило — только для этого Python,
# порта сайта и устройств той же сети (LocalSubnet), запреты этого Python убираются. DND_FIREWALL=0 — не проверять.
# Проверяются только правила Windows: дошли ли телефоны на самом деле и что делает антивирус, отсюда не видно.
# Поэтому спрашиваем один раз: ответ «n» и неудачная попытка запоминаются и вопрос не повторяется.
$fwSkip = Join-Path $data 'lan_firewall_skip.txt'          # ответили «n»
$fwFailed = Join-Path $data 'lan_firewall_failed.txt'      # правило ставили, а проверка всё равно не прошла
$fwAsked = $false

function Get-SitePython {
    # в .venv python.exe только передаёт работу основному Python — сеть слушает он
    if ($Portable) { return $VenvPy }
    try { $base = "$(& $VenvPy -c 'import sys; print(sys._base_executable)' 2>$null)".Trim() } catch { $base = '' }
    if ($base -and (Test-Path -LiteralPath $base)) { return $base }
    return $VenvPy
}

# Что не сходится: по строке на закрытый адаптер (Alias, Kind, Why: 'block' — есть запрет, 'noallow' — нет разрешения).
# Пусто — открыто или проверить нельзя: если правила не читаются, это не «закрыто».
function Get-ClosedNetworks([string]$Program, [string[]]$Aliases) {
    $kinds = @{}
    foreach ($a in $Aliases) {
        try {
            $cat = "$((Get-NetConnectionProfile -InterfaceAlias $a -ErrorAction Stop | Select-Object -First 1).NetworkCategory)"
            $cat = $cat -replace 'Authenticated$', ''                     # DomainAuthenticated — профиль Domain
            if ($cat -and "$((Get-NetFirewallProfile -Name $cat -ErrorAction Stop).Enabled)" -eq 'True') { $kinds[$a] = $cat }
        } catch {}
    }
    if (-not $kinds.Count) { return @() }
    try {
        $filters = @()
        try { $filters = @(Get-NetFirewallApplicationFilter -Program $Program -ErrorAction Stop) }
        catch { if ("$($_.CategoryInfo.Category)" -ne 'ObjectNotFound') { throw } }     # «нет ни одного правила» — не ошибка
        $rules = @($filters | ForEach-Object { $_ | Get-NetFirewallRule -ErrorAction Stop } |
            Where-Object { "$($_.Enabled)" -eq 'True' -and "$($_.Direction)" -eq 'Inbound' })
        $allow = @($rules | Where-Object { "$($_.Action)" -eq 'Allow' } | Where-Object {
            $pf = $_ | Get-NetFirewallPortFilter -ErrorAction Stop
            "$($pf.Protocol)" -in 'TCP', 'Any' -and (@($pf.LocalPort) -contains 'Any' -or @($pf.LocalPort) -contains "$Port")
        })
        $block = @($rules | Where-Object { "$($_.Action)" -eq 'Block' })
    } catch { return @() }
    $covers = { param($list, $cat) @($list | Where-Object { "$($_.Profile)" -eq 'Any' -or "$($_.Profile)" -match $cat }).Count -gt 0 }
    foreach ($name in $kinds.Keys) {
        $why = if (& $covers $block $kinds[$name]) { 'block' } elseif (-not (& $covers $allow $kinds[$name])) { 'noallow' }
        if ($why) { [pscustomobject]@{ Alias = $name; Kind = $kinds[$name]; Why = $why } }
    }
}

# сторонние брандмауэры, которые назвались Windows (антивирусы): у них свои правила, наши на них не действуют
function Get-OtherFirewall {
    try {
        return @(Get-CimInstance -Namespace 'root/SecurityCenter2' -ClassName FirewallProduct -ErrorAction Stop |
            ForEach-Object { "$($_.displayName)".Trim() } | Where-Object { $_ } | Select-Object -Unique) -join ', '
    } catch { return '' }
}

function Format-Closed($Closed) {
    $kindNames = @{ Public = 'общественная'; Private = 'частная'; Domain = 'рабочая' }
    foreach ($c in $Closed) {
        $why = if ($c.Why -eq 'block') { 'остался запрет для Python сайта' } else { "не видно разрешения на порт $Port" }
        "сеть «$($c.Alias)» ($($kindNames[$c.Kind])): $why"
    }
}

# '' — правило добавлено; $null — в окне Windows ответили «Нет»; иначе текст ошибки
function Open-Firewall([string]$Program) {
    $p = $Program.Replace("'", "''")
    $log = Join-Path $data 'lan_firewall_error.txt'
    $l = $log.Replace("'", "''")
    Remove-Item -LiteralPath $log -Force -ErrorAction SilentlyContinue
    $script = @"
`$ErrorActionPreference = 'Stop'
try {
    Get-NetFirewallApplicationFilter -Program '$p' -ErrorAction SilentlyContinue | Get-NetFirewallRule |
        Where-Object { "`$(`$_.Direction)" -eq 'Inbound' -and ("`$(`$_.Action)" -eq 'Block' -or `$_.Group -eq 'Turntables') } |
        Remove-NetFirewallRule
    New-NetFirewallRule -DisplayName 'Turntables: сайт для устройств домашней сети' -Group 'Turntables' -Direction Inbound ``
        -Action Allow -Program '$p' -Protocol TCP -LocalPort $Port -RemoteAddress LocalSubnet -Profile Any | Out-Null
    exit 0
} catch { Set-Content -LiteralPath '$l' -Value `$_.Exception.Message -Encoding utf8; exit 1 }
"@
    $enc = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($script))
    try {
        New-Item -ItemType Directory -Force -Path $data | Out-Null
        $proc = Start-Process -FilePath 'powershell.exe' -Verb RunAs -Wait -PassThru -WindowStyle Hidden `
            -ArgumentList '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-EncodedCommand', $enc
    } catch { return $null }
    if ($proc.ExitCode -eq 0) { return '' }
    $why = if (Test-Path -LiteralPath $log) { "$(Get-Content -LiteralPath $log -Raw -Encoding UTF8)".Trim() } else { '' }
    Remove-Item -LiteralPath $log -Force -ErrorAction SilentlyContinue
    return $(if ($why) { $why } else { "код $($proc.ExitCode)" })
}

function Save-FirewallMark([string]$Path, [string]$Text) {
    New-Item -ItemType Directory -Force -Path $data | Out-Null
    Set-Content -LiteralPath $Path -Value $Text -Encoding utf8
}

function Show-FirewallHelp([string[]]$What, [string]$Other) {
    Say ''
    Say '   Не получилось проверить, что телефоны зайдут. Что не сошлось:' 'Yellow'
    foreach ($line in $What) { Say "     • $line" 'Yellow' }
    Say '   Попробуйте открыть адрес сайта на телефоне (он ниже). Открывается — всё в порядке.' 'White'
    if ($Other) {
        Say "   Не открывается — у вас свой брандмауэр: $Other. Разрешите в нём сайт или отметьте домашнюю сеть доверенной." 'White'
    } else {
        Say '   Не открывается — проверьте брандмауэр антивируса, если он есть, и что телефон в той же сети Wi-Fi.' 'White'
    }
    Say '   Больше об этом спрашивать не буду.' 'DarkGray'
}

function Invoke-FirewallCheck([string[]]$Aliases) {
    $sitePy = Get-SitePython
    $closed = @(Get-ClosedNetworks $sitePy $Aliases)
    if (-not $closed) { Remove-Item -LiteralPath $fwFailed -Force -ErrorAction SilentlyContinue; return }
    # уже пробовали с этим же Python и портом — не спрашиваем (папку перенесли или порт другой — спросим снова)
    $key = "$sitePy|$Port"
    if ((Test-Path -LiteralPath $fwFailed) -and "$(Get-Content -LiteralPath $fwFailed -TotalCount 1 -Encoding UTF8)" -eq $key) {
        Say "Если телефоны не заходят, разрешите сайт в брандмауэре (чтобы окно попробовало ещё раз, удалите $fwFailed)." 'DarkGray'
        return
    }
    $script:fwAsked = $true
    $other = Get-OtherFirewall
    $lines = @(
        'Похоже, брандмауэр Windows не пустит к сайту телефоны, планшеты и телевизор из вашей сети.',
        'Могу открыть доступ только для устройств этой же сети: из интернета сайт виден не будет.',
        'Windows спросит «Разрешить этому приложению вносить изменения?» — нажмите «Да».')
    if ($other) { $lines += "У вас ещё стоит свой брандмауэр: $other. Возможно, сайт придётся разрешить и в нём." }
    if (-not (Ask 'ТЕЛЕФОНЫ МОГУТ НЕ ЗАЙТИ: открыть им доступ?' $lines)) {
        Save-FirewallMark $fwSkip 'Не спрашивать про брандмауэр. Удалите этот файл, чтобы окно запуска спросило снова.'
        Say 'Хорошо, больше не спрошу. Передумаете — удалите файл data\lan_firewall_skip.txt.' 'Yellow'
        return
    }
    $err = Open-Firewall $sitePy
    if ($null -eq $err) {
        Say 'Доступ не открыт: в окне Windows не нажали «Да». Спрошу при следующем запуске.' 'Yellow'
        return
    }
    if ($err) {
        Save-FirewallMark $fwFailed $key
        Show-FirewallHelp @("Windows не добавила правило: $err") $other
        return
    }
    $still = @(Get-ClosedNetworks $sitePy @($closed | ForEach-Object { $_.Alias }))
    if ($still) {
        Save-FirewallMark $fwFailed $key
        Show-FirewallHelp (@('разрешение добавлено, но проверка всё равно не прошла') + @(Format-Closed $still)) $other
        return
    }
    Say 'Готово: правило добавлено, телефоны, планшеты и телевизор из этой сети должны заходить.' 'Green'
    if ($other) { Say "Не зайдут — разрешите сайт и в $other." 'White' }
}

if ($lanNames -and $env:DND_FIREWALL -ne '0' -and -not (Test-Path -LiteralPath $fwSkip)) {
    Invoke-FirewallCheck $lanNames
}

Say ''
Say "   На этом компьютере:  $Url" 'Green'
if ($ips) {
    Say '   Телефоны, планшеты и телевизор в этой же сети Wi-Fi:' 'Green'
    $ips | ForEach-Object { Say "      $_" 'Green' }
    if ($firstRun -and -not $fwAsked) { Say '   Если Windows спросит про брандмауэр — отметьте все сети и нажмите «Разрешить».' 'Yellow' }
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
# сайт выходит с кодом $RestartCode, окно запускает его снова (сперва ставит новую версию, если Мастер нажал «Обновить»),
# открытые страницы обновятся сами.
$env:DND_ALLOW_RESTART = '1'
while ($true) {
    & $VenvPy (Join-Path $Root 'app.py')
    if ($LASTEXITCODE -ne $RestartCode) { break }
    Say ''
    Say 'Мастер перезапускает сайт…' 'Cyan'
    $env:DND_NO_BROWSER = '1'          # страница уже открыта и обновится сама
    Install-Ready                      # «Обновить» на сайте: новая версия уже скачана в .update
    Say "Запускаю сайт снова: $Url" 'Green'
}
Say ''
Say 'Сайт остановлен.' 'Yellow'
Read-Host 'Нажмите Enter, чтобы закрыть окно' | Out-Null
