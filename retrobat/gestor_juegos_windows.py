"""Instalación de componentes compartidos para juegos de Windows en el arcade."""
import base64
import ctypes
from pathlib import Path
import platform
import subprocess
import sys


CANCELADO = 20
CON_ERRORES = 10
REINICIAR = 11

# Solo se eleva PowerShell con este código fijo. El Gestor sigue sin elevar.
_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$env:PSModulePath = Join-Path $PSHOME 'Modules'
$env:PATH = [Environment]::SystemDirectory + ';' + [Environment]::GetFolderPath('Windows')
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$Host.UI.RawUI.WindowTitle = 'Complementos para juegos de Windows'
Add-Type -AssemblyName System.Windows.Forms

function Ejecutar($archivo, $argumentos, $directorio = $carpeta) {
    (Start-Process -FilePath $archivo -ArgumentList $argumentos -WorkingDirectory $directorio -Wait -PassThru).ExitCode
}

function Descargar-Microsoft($url, $archivo) {
    Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile $archivo -TimeoutSec 180
    $firma = Get-AuthenticodeSignature -LiteralPath $archivo
    if ($firma.Status -ne 'Valid' -or
        $firma.SignerCertificate.GetNameInfo([Security.Cryptography.X509Certificates.X509NameType]::SimpleName, $false) -ne 'Microsoft Corporation') {
        throw 'La firma de Microsoft no se pudo verificar.'
    }
}

function Componente($nombre, [scriptblock]$instalar, [switch]$visualC) {
    Write-Host "Preparando $nombre..."
    try {
        $codigo = & $instalar
        $estado = switch ($codigo) {
            0 { 'Listo' }
            3010 { $script:reinicio = $true; 'Listo al reiniciar' }
            1641 { $script:reinicio = $true; 'Listo al reiniciar' }
            { $visualC -and $_ -in 1638, -2147023258 } { 'Ya hay una versión instalada' }
            default { throw "Código $codigo" }
        }
    } catch {
        $script:fallos++
        $estado = "Pendiente. $($_.Exception.Message)"
    }
    $script:resultados.Add(('{0}: {1}' -f $nombre, $estado))
    Write-Host $estado
}

function Activar($nombre) {
    $dism = Join-Path ([Environment]::SystemDirectory) 'dism.exe'
    Ejecutar $dism "/Online /Enable-Feature /FeatureName:$nombre /All /NoRestart /Quiet"
}

# Program Files impide que un proceso sin elevar reemplace los archivos descargados.
$carpeta = Join-Path ([Environment]::GetFolderPath('ProgramFiles')) ('Tecnotics-Complementos-' + [Guid]::NewGuid())
$creada = $false
$mutex = New-Object Threading.Mutex($false, 'Global\TecnoticsComplementosWindows')
$ocupado = $false
$resultados = [Collections.Generic.List[string]]::new()
$reinicio = $false
$fallos = 0
try {
    try { $ocupado = $mutex.WaitOne(0) } catch [Threading.AbandonedMutexException] { $ocupado = $true }
    if (!$ocupado) { exit 21 }
    New-Item -ItemType Directory -Path $carpeta | Out-Null
    $creada = $true
    Set-Location -LiteralPath $carpeta
    $env:TEMP = $env:TMP = $carpeta

    $vc2005 = '/Q /C:"msiexec /i ""vcredist.msi"" /quiet /norestart"'
    $paquetes = @(
        @('2005 x86', 'https://download.microsoft.com/download/8/B/4/8B42259F-5D70-43F4-AC2E-4B208FD8D66A/vcredist_x86.EXE', $vc2005)
        @('2005 x64', 'https://download.microsoft.com/download/8/B/4/8B42259F-5D70-43F4-AC2E-4B208FD8D66A/vcredist_x64.EXE', $vc2005)
        @('2008 x86', 'https://download.microsoft.com/download/5/D/8/5D8C65CB-C849-4025-8E95-C3966CAFD8AE/vcredist_x86.exe', '/q /norestart')
        @('2008 x64', 'https://download.microsoft.com/download/5/D/8/5D8C65CB-C849-4025-8E95-C3966CAFD8AE/vcredist_x64.exe', '/q /norestart')
        @('2010 x86', 'https://download.microsoft.com/download/1/6/5/165255E7-1014-4D0A-B094-B6A430A6BFFC/vcredist_x86.exe', '/q /norestart')
        @('2010 x64', 'https://download.microsoft.com/download/1/6/5/165255E7-1014-4D0A-B094-B6A430A6BFFC/vcredist_x64.exe', '/q /norestart')
        @('2012 x86', 'https://download.microsoft.com/download/1/6/B/16B06F60-3B20-4FF2-B699-5E9B7962F9AE/VSU_4/vcredist_x86.exe', '/install /quiet /norestart')
        @('2012 x64', 'https://download.microsoft.com/download/1/6/B/16B06F60-3B20-4FF2-B699-5E9B7962F9AE/VSU_4/vcredist_x64.exe', '/install /quiet /norestart')
        @('2013 x86', 'https://aka.ms/highdpimfc2013x86enu', '/install /quiet /norestart')
        @('2013 x64', 'https://aka.ms/highdpimfc2013x64enu', '/install /quiet /norestart')
        @('v14 x86', 'https://aka.ms/vc14/vc_redist.x86.exe', '/install /quiet /norestart')
        @('v14 x64', 'https://aka.ms/vc14/vc_redist.x64.exe', '/install /quiet /norestart')
    )
    foreach ($paquete in $paquetes) {
        Componente "Visual C++ $($paquete[0])" {
            $instalador = Join-Path $carpeta ("vc-$($paquete[0]).exe" -replace ' ', '-')
            Descargar-Microsoft $paquete[1] $instalador
            Ejecutar $instalador $paquete[2]
        } -visualC
    }

    Componente 'DirectX para juegos antiguos' {
        $instalador = Join-Path $carpeta 'directx.exe'
        Descargar-Microsoft 'https://download.microsoft.com/download/8/4/a/84a35bf1-dafe-4ae8-82af-ad2ae20b6b14/directx_Jun2010_redist.exe' $instalador
        $extraido = Join-Path $carpeta 'DirectX'
        New-Item -ItemType Directory -Path $extraido | Out-Null
        $codigo = Ejecutar $instalador ('/Q /T:"' + $extraido + '"')
        if ($codigo -ne 0) { throw "No se pudo extraer DirectX (código $codigo)." }
        Ejecutar (Join-Path $extraido 'DXSETUP.exe') '/silent' $extraido
    }

    Componente '.NET Framework 3.5' {
        if ([int](Get-ItemPropertyValue 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion' CurrentBuildNumber) -lt 28000) {
            Activar 'NetFx3'
        } else {
            $instalador = Join-Path $carpeta 'netfx35.exe'
            Descargar-Microsoft 'https://go.microsoft.com/fwlink/?LinkID=2337635' $instalador
            Ejecutar $instalador '/quiet /norestart'
        }
    }

    Componente '.NET Framework 4.8' {
        $clave = 'HKLM:\SOFTWARE\Microsoft\NET Framework Setup\NDP\v4\Full'
        if ((Get-ItemPropertyValue -LiteralPath $clave -Name Release -ErrorAction SilentlyContinue) -ge 528040) {
            0
        } else {
            $instalador = Join-Path $carpeta 'netfx48.exe'
            Descargar-Microsoft 'https://go.microsoft.com/fwlink/?linkid=2088631' $instalador
            Ejecutar $instalador '/q /norestart'
        }
    }
    Componente 'Microsoft XNA Framework 4.0' {
        $msi = Join-Path $carpeta 'xnafx40_redist.msi'
        Descargar-Microsoft 'https://download.microsoft.com/download/5/3/a/53a804c8-ec78-43cd-a0f0-2fb4d45603d3/xnafx40_redist.msi' $msi
        Ejecutar (Join-Path ([Environment]::SystemDirectory) 'msiexec.exe') ('/i "' + $msi + '" /qn /norestart')
    }
    Componente 'OpenAL' {
        $zip = Join-Path $carpeta 'openal.zip'
        Invoke-WebRequest -UseBasicParsing -Uri 'https://openal.org/downloads/oalinst.zip' -OutFile $zip -TimeoutSec 180
        $esperado = 'D165BCB7628FD950D14847585468CC11943B2A1DA92A59A839D397C68F9D4B06'
        if ((Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash -ne $esperado) {
            throw 'El archivo de OpenAL no coincide con la descarga verificada.'
        }
        Expand-Archive -LiteralPath $zip -DestinationPath $carpeta
        $codigo = Ejecutar (Join-Path $carpeta 'oalinst.exe') '/s'
        if ($codigo -eq 1) { 3010 } else { $codigo }
    }

    Componente 'DirectPlay' { Activar 'DirectPlay' }

    if ($reinicio) { $resultados.Add('Reinicia Windows para aplicar los cambios pendientes.') }
    $icono = if ($fallos) { 'Warning' } else { 'Information' }
    [void][Windows.Forms.MessageBox]::Show(($resultados -join [Environment]::NewLine),
        'Complementos para juegos de Windows', 'OK', $icono)
    if ($fallos) { exit 10 }
    if ($reinicio) { exit 11 }
    exit 0
} catch {
    [void][Windows.Forms.MessageBox]::Show($_.Exception.Message, 'Complementos para juegos de Windows')
    exit 10
} finally {
    Set-Location -LiteralPath ([Environment]::SystemDirectory)
    if ($creada) { Remove-Item -LiteralPath $carpeta -Recurse -Force -ErrorAction SilentlyContinue }
    if ($ocupado) { $mutex.ReleaseMutex() }
    $mutex.Dispose()
}
"""


def windows_compatible():
    return (sys.platform == "win32" and sys.getwindowsversion().build >= 10240
            and platform.machine().lower() in {"amd64", "x86_64"})


def _powershell():
    ruta = ctypes.create_unicode_buffer(32768)
    if not ctypes.windll.kernel32.GetSystemDirectoryW(ruta, len(ruta)):
        raise ctypes.WinError()
    return Path(ruta.value) / "WindowsPowerShell" / "v1.0" / "powershell.exe"


def instalar():
    if not windows_compatible():
        raise ValueError("Esta opción requiere Windows 10 u 11 de 64 bits (x64).")
    powershell = _powershell()
    codigo = base64.b64encode(_SCRIPT.encode("utf-16-le")).decode("ascii")
    lanzador = (
        "$ErrorActionPreference = 'Stop'; try { "
        "$p = Start-Process (Join-Path $PSHOME 'powershell.exe') "
        f"-ArgumentList '-NoLogo -NoProfile -EncodedCommand {codigo}' "
        "-WorkingDirectory ([Environment]::SystemDirectory) -Verb RunAs -Wait -PassThru; "
        "exit $p.ExitCode } catch { "
        "$e = $_.Exception; while ($e) { "
        "if ($e -is [ComponentModel.Win32Exception] -and $e.NativeErrorCode -eq 1223) { exit 20 }; "
        "$e = $e.InnerException }; exit 22 }"
    )
    argumentos = [str(powershell), "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", lanzador]
    opciones = dict(cwd=powershell.parent, stdin=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
    if not getattr(sys, "frozen", False):
        return subprocess.run(argumentos, **opciones).returncode

    # PyInstaller añade su carpeta de DLL al proceso. Los programas de Windows
    # deben arrancar con su propia búsqueda y el Gestor la recupera al instante.
    kernel = ctypes.windll.kernel32
    if not kernel.SetDllDirectoryW(None):
        raise ctypes.WinError()
    try:
        proceso = subprocess.Popen(argumentos, **opciones)
    finally:
        kernel.SetDllDirectoryW(sys._MEIPASS)
    return proceso.wait()
