$ErrorActionPreference = 'Stop'
$base = 'http://127.0.0.1:8000/api/mobile/v1'
$senha = Read-Host 'Informe a senha de telix_mobile_dev' -AsSecureString
$cred = [System.Management.Automation.PSCredential]::new('telix_mobile_dev', $senha)
try {
    $env:TELIX_TEST_PASSWORD = $cred.GetNetworkCredential().Password
    $codigo = @'
import os
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password
from django.utils import timezone
from core.models import LoginSecurity
u = get_user_model().objects.get(username='telix_mobile_dev')
s = LoginSecurity.objects.filter(user=u).first()
ok = check_password(os.environ['TELIX_TEST_PASSWORD'], u.password)
locked = bool(s and s.locked_until and s.locked_until > timezone.now())
allowed = u.is_active and u.groups.filter(name='TELIX_MOBILE_ACCESS').exists()
print('Senha correta:', ok)
print('Bloqueio ativo:', locked)
print('Acesso Mobile:', allowed)
raise SystemExit(0 if ok and not locked and allowed else 2)
'@
    python manage.py shell -c $codigo
    if ($LASTEXITCODE -ne 0) { Write-Host 'Teste HTTP cancelado.'; return }
    $body = @{username='telix_mobile_dev'; password=$env:TELIX_TEST_PASSWORD} | ConvertTo-Json -Compress
    Write-Host '=== LOGIN ==='
    $login = Invoke-RestMethod -Method Post -Uri "$base/auth/login/" -ContentType 'application/json; charset=utf-8' -Body ([System.Text.Encoding]::UTF8.GetBytes($body))
    if (-not $login.token) { throw 'Login sem token.' }
    Write-Host 'Login OK; token recebido.'
    $headers = @{Authorization="Token $($login.token)"; Accept='application/json'}
    try {
        $me = Invoke-RestMethod -Uri "$base/auth/me/" -Headers $headers
        Write-Host 'Usuario:' $me.user.username
        $homeResponse = Invoke-RestMethod -Uri "$base/home/" -Headers $headers
        Write-Host 'Condicoes:' $homeResponse.data.condicoes_home.Count
        Write-Host 'Tratamentos:' $homeResponse.data.tratamentos_home.Count
    } finally {
        $logout = Invoke-RestMethod -Method Post -Uri "$base/auth/logout/" -Headers $headers
        Write-Host 'Logout:' $logout.status
    }
    try {
        Invoke-RestMethod -Uri "$base/home/" -Headers $headers | Out-Null
        Write-Host 'ERRO: token ainda valido.'
    } catch {
        if ($_.Exception.Response -and [int]$_.Exception.Response.StatusCode -eq 401) { Write-Host 'HTTP 401: token revogado.' } else { throw }
    }
} catch {
    Write-Host 'Falha:' $_.Exception.Message
    if ($_.Exception.Response) { Write-Host 'HTTP:' ([int]$_.Exception.Response.StatusCode) }
} finally {
    Remove-Item Env:TELIX_TEST_PASSWORD -ErrorAction SilentlyContinue
    Remove-Variable senha,cred,body,login,headers -ErrorAction SilentlyContinue
}

