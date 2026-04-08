param(
    [string]$BaseUrl = "http://127.0.0.1:8000"
)

$ErrorActionPreference = "Stop"

$requiredFields = @(
    "upc",
    "product_name",
    "brand",
    "model",
    "category",
    "description",
    "weight",
    "material"
)

$testCases = @(
    @{
        Name = "Full payload"
        Body = @{
            upc = "999888777666"
            product_name = "Wireless Mouse"
            brand = "LogiTech"
            model = "M185"
        }
    },
    @{
        Name = "Only UPC"
        Body = @{
            upc = "111222333444"
        }
    },
    @{
        Name = "Minimal brand and model"
        Body = @{
            upc = "555666777888"
            brand = "Sony"
            model = "WH-1000XM5"
        }
    }
)

function Test-Condition {
    param(
        [string]$Label,
        [bool]$Condition
    )

    if ($Condition) {
        Write-Host "PASS: $Label" -ForegroundColor Green
    }
    else {
        Write-Host "FAIL: $Label" -ForegroundColor Red
    }
}

try {
    $health = Invoke-RestMethod -Method Get -Uri "$BaseUrl/health"
    Test-Condition -Label "Health endpoint responds with ok" -Condition ($health.status -eq "ok")
}
catch {
    Write-Host "FAIL: Health check failed: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}

foreach ($case in $testCases) {
    Write-Host ""
    Write-Host "Running case: $($case.Name)" -ForegroundColor Cyan

    $json = $case.Body | ConvertTo-Json -Depth 5

    try {
        $response = Invoke-RestMethod -Method Post -Uri "$BaseUrl/identify" -ContentType "application/json" -Body $json
    }
    catch {
        Write-Host "FAIL: Request failed: $($_.Exception.Message)" -ForegroundColor Red
        continue
    }

    Test-Condition -Label "Has product object" -Condition ($null -ne $response.product)
    Test-Condition -Label "Has sources_used array" -Condition ($null -ne $response.sources_used)

    $confidenceOk = $response.confidence_score -ge 0.0 -and $response.confidence_score -le 1.0
    Test-Condition -Label "confidence_score in range [0,1]" -Condition $confidenceOk

    $upcMatches = $response.product.upc -eq $case.Body.upc
    Test-Condition -Label "UPC matches request" -Condition $upcMatches

    foreach ($field in $requiredFields) {
        $exists = $null -ne $response.product.$field
        Test-Condition -Label "Field present in response: $field" -Condition $exists
    }

    $sources = @($response.sources_used)
    $sourceText = ($sources -join ", ")
    Write-Host "Sources used: $sourceText"

    if ($sources -contains "tavily") {
        Write-Host "INFO: Tavily enrichment used for this case." -ForegroundColor Yellow
    }
    else {
        Write-Host "INFO: Tavily not used for this case (data may already be complete or cached)." -ForegroundColor Yellow
    }

    Write-Host "Returned confidence_score: $($response.confidence_score)"
    Write-Host "Returned product:" 
    $response.product | ConvertTo-Json -Depth 10
}
