# Installe les outils OSINT dans Tools\ (clone + dépendances Python + binaires).
# Usage : .\install.ps1            tout installer (les outils déjà présents sont sautés)
#         .\install.ps1 -Only sherlock,holehe
param([string[]]$Only, [string]$ToolsDir = (Join-Path $PSScriptRoot 'Tools'))

$ErrorActionPreference = 'Continue'
# dossier (relatif à Tools) | dépôt | dépendances : pip = requirements/pyproject, pipfree = requirements sans versions figées, bin = exe de la release, zip = paquet ZIP de la release, none = clone seul
$tools = @(
    'blackbird|p1ngul1n0/blackbird|pip', 'Eyes|N0rz3/Eyes|pip', 'GitSint|N0rz3/GitSint|pip', 'Zehef|N0rz3/Zehef|pip',
    'h8mail|khast3x/h8mail|pip', 'holehe|megadose/holehe|pip', 'toutatis|megadose/toutatis|pip',
    'instagrapi|subzeroid/instagrapi|pip', 'maigret|soxoj/maigret|pip', 'socid-extractor|soxoj/socid-extractor|pip',
    'sherlock|sherlock-project/sherlock|pip', 'robofinder|Spix0r/robofinder|pip', 'stem|torproject/stem|pip',
    'torrequest|erdiaker/torrequest|pip', 'twint|twintproject/twint|none', 'user-scanner|kaifcodec/user-scanner|pip',
    'Photon|s0md3v/Photon|pip',
    'youtube-transcript-api|jdepoix/youtube-transcript-api|pip',
    'youtube-comment-downloader|egbertbouman/youtube-comment-downloader|pip', 'yt-dlp|yt-dlp/yt-dlp|pip',
    'yesitsme|0x0be/yesitsme|pipfree', 'nmap|nmap/nmap|none', 'Consensus|OSINT-Experts-Society/Consensus-OSINT|zip',
    'phoneinfoga|sundowndev/phoneinfoga|bin', 'xurlfind3r|hueristiq/xurlfind3r|bin',
    'DarkWeb/OnionSearch|megadose/OnionSearch|pip', 'DarkWeb/darkdump|josh0xA/darkdump|pip',
    'DarkWeb/TorCrawl|MikeMeliz/TorCrawl.py|pip', 'DarkWeb/TorBot|DedSecInside/TorBot|pip',
    'DarkWeb/onioff|k4m4/onioff|pip', 'DarkWeb/Katana|adnane-X-tebbaa/Katana|pip', 'DarkWeb/Darkus|Lucksi/Darkus|pip',
    # configuration manuelle (voir leur README) : clone seul
    'DarkWeb/robin|apurvsinghgautam/robin|none', 'DarkWeb/VigilantOnion|andreyglauzer/VigilantOnion|none',
    'DarkWeb/OnionIngestor|danieleperera/OnionIngestor|none', 'DarkWeb/midnight_sea|RicYaben/midnight_sea|none',
    'DarkWeb/pryingdeep|iudicium/pryingdeep|none', 'DarkWeb/onionscan|s-rah/onionscan|none',
    'DarkWeb/docker-onion-nmap|milesrichardson/docker-onion-nmap|none', 'DarkWeb/darkfox|aryanguenthner/darkfox|none',
    'DarkWeb/ahmia-site|ahmia/ahmia-site|none', 'DarkWeb/deepdarkCTI|fastfire/deepdarkCTI|none'
)

foreach ($c in 'git', 'python') {
    if (-not (Get-Command $c -ErrorAction SilentlyContinue)) { Write-Error "$c introuvable dans le PATH."; exit 1 }
}
python -m pip install -q -r (Join-Path $PSScriptRoot 'requirements.txt')

$failed = @()
foreach ($line in $tools) {
    $folder, $repo, $deps = $line.Split('|')
    if ($Only -and ($Only -notcontains (Split-Path $folder -Leaf))) { continue }
    $dest = Join-Path $ToolsDir $folder
    Write-Host "== $folder" -ForegroundColor Cyan
    if ($deps -eq 'zip') {
        # paquet d'installation publié en release (ZIP avec un dossier racine) : extrait tel quel
        if (Test-Path $dest) { continue }
        try {
            $rel = Invoke-RestMethod "https://api.github.com/repos/$repo/releases/latest"
            $asset = $rel.assets | Where-Object { $_.name -like '*.zip' } | Select-Object -First 1
            $tmp = Join-Path $env:TEMP "osint-$($asset.name)"
            Invoke-WebRequest $asset.browser_download_url -OutFile $tmp
            $out = Join-Path $env:TEMP 'osint-zip'
            Remove-Item $out -Recurse -Force -ErrorAction SilentlyContinue
            Expand-Archive $tmp $out -ErrorAction Stop
            New-Item -ItemType Directory -Force (Split-Path $dest) | Out-Null
            Move-Item (Get-ChildItem $out -Directory | Select-Object -First 1).FullName $dest -ErrorAction Stop
        } catch { Write-Warning "$folder : $_"; $failed += $folder }
        continue
    }
    if (-not (Test-Path $dest)) {
        git clone --depth 1 "https://github.com/$repo" $dest
        # clone raté (réseau, disque plein) : on retire le dossier partiel, sinon les lancements suivants le croient installé
        if ($LASTEXITCODE -ne 0) { Remove-Item $dest -Recurse -Force -ErrorAction SilentlyContinue; $failed += $folder; continue }
    }
    if ($deps -eq 'pipfree') {
        # versions figées trop vieilles (ex. httpx 0.17 casse tous les outils sous Python 3.13) : on installe sans les versions
        $names = (Get-Content (Join-Path $dest 'requirements.txt')) -replace '\s*[=<>~!;#].*', '' | Where-Object { $_ }
        python -m pip install -q -U @names
        if ($LASTEXITCODE -ne 0) { $failed += $folder }
    }
    elseif ($deps -eq 'pip') {
        Push-Location $dest
        if (Test-Path 'requirements.txt') { python -m pip install -q -r requirements.txt }
        # pas de -e : une install éditable met la racine du dépôt dans le path (le utils/ de maigret cachait celui de Blackbird)
        elseif ((Test-Path 'pyproject.toml') -or (Test-Path 'setup.py')) { python -m pip install -q . }
        if ($LASTEXITCODE -ne 0) { $failed += $folder }
        Pop-Location
    }
    elseif ($deps -eq 'bin') {
        $name = Split-Path $folder -Leaf
        $exe = Join-Path $dest "bin\$name.exe"
        if (Test-Path $exe) { continue }
        try {
            $rel = Invoke-RestMethod "https://api.github.com/repos/$repo/releases/latest"
            $asset = $rel.assets | Where-Object { $_.name -match 'windows' -and $_.name -match 'amd64|x86_64' } | Select-Object -First 1
            $tmp = Join-Path $env:TEMP $asset.name
            Invoke-WebRequest $asset.browser_download_url -OutFile $tmp
            $out = Join-Path $env:TEMP "osint-$name"
            New-Item -ItemType Directory -Force $out | Out-Null
            if ($asset.name -like '*.zip') { Expand-Archive $tmp $out -Force } else { tar -xzf $tmp -C $out }
            New-Item -ItemType Directory -Force (Join-Path $dest 'bin') | Out-Null
            Get-ChildItem $out -Recurse -Filter "$name.exe" | Select-Object -First 1 | Copy-Item -Destination $exe
            if (-not (Test-Path $exe)) { throw "$name.exe absent de l'archive" }
        } catch { Write-Warning "$folder : $_"; $failed += $folder }
    }
}

# Nmap s'utilise installé (le clone ne sert que de dossier) ; ngrok est optionnel.
if (-not (Get-Command nmap -ErrorAction SilentlyContinue) -and -not $Only) {
    Write-Host "Nmap : installateur officiel sur https://nmap.org/download.html (droits admin ; winget ne propose que la 7.80 de 2019)" -ForegroundColor Yellow
}
if (-not $Only -and (Read-Host 'Créer un raccourci sur le Bureau ? (O/n)') -notmatch '^[nN]') {
    $launcher = Join-Path $PSScriptRoot 'launcher'
    $lnk = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) 'Noctule.lnk'))
    $pyw = (Get-Command pythonw -ErrorAction SilentlyContinue).Source
    if ($pyw) { $lnk.TargetPath = $pyw; $lnk.Arguments = '"' + (Join-Path $launcher 'osint_launcher.py') + '"' }
    else { $lnk.TargetPath = Join-Path $launcher 'Noctule.bat' }
    $lnk.WorkingDirectory = $launcher
    $lnk.IconLocation = Join-Path $launcher 'icon.ico'
    $lnk.Save()
    Write-Host 'Raccourci « Noctule » créé sur le Bureau.' -ForegroundColor Green
}
if ($failed) { Write-Warning ("Échecs : " + ($failed -join ', ') + " (relancez install.ps1 pour réessayer ces outils)"); exit 1 }
Write-Host "Installation terminée." -ForegroundColor Green
