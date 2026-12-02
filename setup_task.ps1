<#
.SYNOPSIS
    Registra uma tarefa agendada no Windows para executar o Jellyfin Auto Organizer a cada 30 minutos.
#>
$TaskName = "JellyfinAutoOrganizer"
$ProjectDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$PythonExe = (Get-Command python).Source

$Action = New-ScheduledTaskAction `
    -Execute $PythonExe `
    -Argument "-m jellyfin_organizer" `
    -WorkingDirectory $ProjectDir

$Trigger = New-ScheduledTaskTrigger `
    -Once `
    -At (Get-Date).AddMinutes(1) `
    -RepetitionInterval (New-TimeSpan -Minutes 30)

$Settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable `
    -Hidden

Register-ScheduledTask `
    -TaskName $TaskName `
    -Action $Action `
    -Trigger $Trigger `
    -Settings $Settings `
    -Description "Categoriza, corrige capas/sinopses e baixa legendas automaticamente no Jellyfin (PennerServer)." `
    -Force

Write-Host "Tarefa '$TaskName' registrada com sucesso! Execucao a cada 30 minutos." -ForegroundColor Green
