# Exporta um lote ja gerado com o PowerPoint instalado no Windows.
param([string]$PastaPptx)
$ErrorActionPreference = 'Stop'
if (-not $PastaPptx) { $PastaPptx = Read-Host 'Caminho da pasta onde voce extraiu os PPTX' }
$origem = (Resolve-Path -LiteralPath $PastaPptx.Trim('"')).ProviderPath
$arquivos = @(Get-ChildItem -LiteralPath $origem -Filter '*.pptx' -File | Sort-Object Name)
if (-not $arquivos.Count) { throw 'Nenhum PPTX encontrado na pasta.' }
$destino = Join-Path $origem 'PDF-PowerPoint'
New-Item -ItemType Directory -Force -Path $destino | Out-Null
$pp = New-Object -ComObject PowerPoint.Application
try {
    foreach ($arq in $arquivos) {
        if ($arq.Name -notmatch '^([0-9]{8})_') { throw "Nome do arquivo sem numero de oito digitos: $($arq.Name)" }
        $numero = [int]$Matches[1]
        $pdf = Join-Path $destino "LAUDO ($numero).pdf"
        if (Test-Path -LiteralPath $pdf) { throw "Ja existe um PDF em $pdf. Mova ou remova o arquivo antes de repetir." }
        $pres = $pp.Presentations.Open($arq.FullName, -1, 0, 0)
        try { $pres.SaveAs($pdf, 32) }
        finally { $pres.Close(); [void][Runtime.InteropServices.Marshal]::ReleaseComObject($pres) }
        Write-Output $pdf
    }
}
finally { [void][Runtime.InteropServices.Marshal]::ReleaseComObject($pp) }
