import ssl
import socket
from datetime import datetime
from urllib.parse import urlparse

def obtener_dias_ssl(url):
    """Calcula los días restantes de validez del certificado SSL para URLs HTTPS."""
    if not url or not url.lower().startswith("https://"):
        return "-"
    try:
        parsed = urlparse(url)
        hostname = parsed.hostname
        port = parsed.port or 443
        
        ctx = ssl.create_default_context()
        ctx.check_hostname = True
        
        with socket.create_connection((hostname, port), timeout=4) as sock:
            with ctx.wrap_socket(sock, server_hostname=hostname) as ssock:
                cert = ssock.getpeercert()
                not_after_str = cert['notAfter']
                expire_date = datetime.strptime(not_after_str, '%b %d %H:%M:%S %Y %Z')
                dias = (expire_date - datetime.utcnow()).days
                return dias
    except Exception:
        # Fallback para certificados autofirmados o errores de verificación
        try:
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            with socket.create_connection((hostname, port), timeout=4) as sock:
                with ctx.wrap_socket(sock, server_hostname=hostname) as ssock:
                    der = ssock.getpeercert(binary_form=True)
                    try:
                        from cryptography import x509
                        cert_obj = x509.load_der_x509_certificate(der)
                        expire_date = cert_obj.not_valid_after_utc.replace(tzinfo=None)
                        return (expire_date - datetime.utcnow()).days
                    except Exception:
                        return "Autofirmado"
        except Exception:
            return "Error SSL"