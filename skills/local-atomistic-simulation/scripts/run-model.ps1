param(
    [ValidateSet('mace', 'dpa4', 'mattersim', 'grace')]
    [string]$Backend,
    [string]$Structure,
    [string]$OutputPath,
    [int]$Steps = 30,
    [double]$Fmax = 0.05,
    [switch]$RelaxCell
)
$root = if ($env:ATOMISTIC_ROOT) {
    (Resolve-Path -LiteralPath $env:ATOMISTIC_ROOT -ErrorAction Stop).Path
} else {
    (Resolve-Path -LiteralPath "$PSScriptRoot/../../..").Path
}
if (!$Backend) {
    $default = Join-Path $root 'benchmark/default-backend.txt'
    $Backend = if (Test-Path -LiteralPath $default) {
        (Get-Content -LiteralPath $default -TotalCount 1).Trim()
    } else {
        'mattersim'
    }
}
$envName = switch ($Backend) {
    'mace' { 'mace' }
    'dpa4' { 'dpa4-win' }
    'mattersim' { 'mattersim-win' }
    'grace' { 'grace-win' }
    default { throw "Unknown backend $Backend" }
}
$arguments = @('--backend', $Backend, '--steps', $Steps, '--fmax', $Fmax)
if ($Structure) { $arguments += @('--structure', $Structure) }
if ($OutputPath) { $arguments += @('--output', $OutputPath) }
if ($RelaxCell) { $arguments += '--relax-cell' }
$python = Join-Path $root "envs/$envName/Scripts/python.exe"
& $python (Join-Path $PSScriptRoot 'run_model.py') @arguments
exit $LASTEXITCODE
