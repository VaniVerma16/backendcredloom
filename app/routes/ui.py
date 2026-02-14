from fastapi import APIRouter
from fastapi.responses import HTMLResponse

router = APIRouter(tags=["ui"])


@router.get("/", response_class=HTMLResponse)
def index():
    """Minimal test UI."""
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <title>Credloom Marketplace</title>
        <style>
            body { font-family: Arial, sans-serif; max-width: 800px; margin: 50px auto; padding: 20px; }
            h1 { color: #333; }
            .section { margin: 20px 0; padding: 15px; border: 1px solid #ddd; border-radius: 5px; }
            button { padding: 10px 20px; margin: 5px; cursor: pointer; }
            input { padding: 8px; margin: 5px; width: 200px; }
        </style>
    </head>
    <body>
        <h1>Credloom Marketplace Engine</h1>
        <p>API Documentation: <a href="/docs">/docs</a></p>
        <div class="section">
            <h2>Auth</h2>
            <button onclick="getNonce()">Get Nonce</button>
            <input type="text" id="wallet" placeholder="0x...">
            <div id="nonce-result"></div>
        </div>
        <div class="section">
            <h2>Onboarding</h2>
            <button onclick="getCreditProfile()">Get Credit Profile</button>
            <div id="credit-result"></div>
        </div>
        <script>
            const API_BASE = window.location.origin;
            let token = localStorage.getItem('token');
            let wallet = localStorage.getItem('wallet');
            
            if (wallet) {
                document.getElementById('wallet').value = wallet;
            }
            
            async function getNonce() {
                const wallet = document.getElementById('wallet').value;
                const res = await fetch(`${API_BASE}/auth/nonce?wallet=${wallet}`);
                const data = await res.json();
                document.getElementById('nonce-result').innerHTML = `Nonce: ${data.nonce}`;
            }
            
            async function getCreditProfile() {
                if (!token) {
                    alert('Please authenticate first');
                    return;
                }
                const res = await fetch(`${API_BASE}/onboarding/me/credit`, {
                    headers: { 'Authorization': `Bearer ${token}` }
                });
                const data = await res.json();
                document.getElementById('credit-result').innerHTML = 
                    `<pre>${JSON.stringify(data, null, 2)}</pre>`;
            }
        </script>
    </body>
    </html>
    """
