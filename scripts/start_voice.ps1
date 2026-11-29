param([string]$Python = 'D:\Competitions\AOU\Simulation work\.venv\Scripts\python.exe')
$ErrorActionPreference = 'Stop'
& $Python -m voice.livekit_worker dev
