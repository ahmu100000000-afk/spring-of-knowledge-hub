"""
Security Headers Middleware
Implements comprehensive security headers for protection against common web vulnerabilities
"""

from fastapi import Request
from fastapi.responses import Response
from typing import Callable
import hashlib
import secrets
import base64

class SecurityHeadersMiddleware:
    """
    Middleware to add security headers to all responses
    """

    def __init__(
        self,
        app,
        enable_hsts: bool = True,
        enable_csp: bool = True,
        csp_directives: dict = None,
        enable_permissions_policy: bool = True
    ):
        self.app = app
        self.enable_hsts = enable_hsts
        self.enable_csp = enable_csp
        self.csp_directives = csp_directives or self.get_default_csp()
        self.enable_permissions_policy = enable_permissions_policy

    async def __call__(self, request: Request, call_next: Callable) -> Response:
        # Generate nonce for CSP
        nonce = base64.b64encode(secrets.token_bytes(16)).decode('utf-8')
        request.state.csp_nonce = nonce

        # Process the request
        response = await call_next(request)

        # Add security headers
        self.add_security_headers(response, nonce)

        return response

    def add_security_headers(self, response: Response, nonce: str):
        """Add comprehensive security headers to response"""

        # Prevent MIME type sniffing
        response.headers["X-Content-Type-Options"] = "nosniff"

        # Prevent clickjacking
        response.headers["X-Frame-Options"] = "DENY"

        # Enable XSS protection (legacy browsers)
        response.headers["X-XSS-Protection"] = "1; mode=block"

        # Control referrer information
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"

        # HTTP Strict Transport Security
        if self.enable_hsts:
            response.headers["Strict-Transport-Security"] = (
                "max-age=31536000; includeSubDomains; preload"
            )

        # Content Security Policy
        if self.enable_csp:
            csp = self.build_csp(nonce)
            response.headers["Content-Security-Policy"] = csp

        # Permissions Policy (formerly Feature Policy)
        if self.enable_permissions_policy:
            response.headers["Permissions-Policy"] = (
                "camera=(), "
                "microphone=(), "
                "geolocation=(), "
                "payment=(), "
                "usb=(), "
                "magnetometer=(), "
                "gyroscope=(), "
                "accelerometer=()"
            )

        # Additional security headers
        response.headers["X-Permitted-Cross-Domain-Policies"] = "none"
        response.headers["Cross-Origin-Embedder-Policy"] = "require-corp"
        response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
        response.headers["Cross-Origin-Resource-Policy"] = "same-origin"

    def get_default_csp(self) -> dict:
        """Get default CSP directives"""
        return {
            "default-src": ["'self'"],
            "script-src": ["'self'", "'nonce-{nonce}'"],
            "style-src": ["'self'", "'unsafe-inline'"],  # Consider using nonce for styles too
            "img-src": ["'self'", "data:", "https:"],
            "font-src": ["'self'", "data:"],
            "connect-src": ["'self'"],
            "media-src": ["'self'"],
            "object-src": ["'none'"],
            "frame-src": ["'none'"],
            "base-uri": ["'self'"],
            "form-action": ["'self'"],
            "frame-ancestors": ["'none'"],
            "upgrade-insecure-requests": [],
            "block-all-mixed-content": []
        }

    def build_csp(self, nonce: str) -> str:
        """Build CSP header string from directives"""
        csp_parts = []

        for directive, values in self.csp_directives.items():
            if not values:
                # Directives without values
                csp_parts.append(directive)
            else:
                # Replace nonce placeholder
                processed_values = [
                    v.format(nonce=nonce) if '{nonce}' in v else v
                    for v in values
                ]
                csp_parts.append(f"{directive} {' '.join(processed_values)}")

        return "; ".join(csp_parts)


class CSRFMiddleware:
    """
    CSRF Protection Middleware
    Implements double-submit cookie pattern for CSRF protection
    """

    def __init__(
        self,
        app,
        cookie_name: str = "csrf_token",
        header_name: str = "X-CSRF-Token",
        exclude_paths: list = None,
        secure: bool = True,
        samesite: str = "strict"
    ):
        self.app = app
        self.cookie_name = cookie_name
        self.header_name = header_name
        self.exclude_paths = exclude_paths or ["/docs", "/openapi.json", "/health"]
        self.secure = secure
        self.samesite = samesite

    async def __call__(self, request: Request, call_next: Callable) -> Response:
        # Skip CSRF check for excluded paths
        if request.url.path in self.exclude_paths:
            return await call_next(request)

        # Skip CSRF check for safe methods
        if request.method in ["GET", "HEAD", "OPTIONS"]:
            response = await call_next(request)
            # Set CSRF token cookie for GET requests
            if request.method == "GET":
                self.set_csrf_cookie(request, response)
            return response

        # Verify CSRF token for state-changing methods
        if not self.verify_csrf_token(request):
            from fastapi.responses import JSONResponse
            return JSONResponse(
                status_code=403,
                content={"detail": "CSRF verification failed"}
            )

        response = await call_next(request)
        return response

    def set_csrf_cookie(self, request: Request, response: Response):
        """Set CSRF token cookie"""
        # Check if token already exists
        existing_token = request.cookies.get(self.cookie_name)
        if not existing_token:
            # Generate new token
            token = secrets.token_urlsafe(32)
            response.set_cookie(
                key=self.cookie_name,
                value=token,
                secure=self.secure,
                httponly=False,  # Must be readable by JavaScript
                samesite=self.samesite,
                max_age=3600  # 1 hour
            )

    def verify_csrf_token(self, request: Request) -> bool:
        """Verify CSRF token from cookie and header match"""
        cookie_token = request.cookies.get(self.cookie_name)
        header_token = request.headers.get(self.header_name)

        if not cookie_token or not header_token:
            return False

        # Constant-time comparison to prevent timing attacks
        return secrets.compare_digest(cookie_token, header_token)


def add_security_headers(app):
    """Convenience function to add all security middleware to app"""
    from ..main import app as fastapi_app
    import os

    # Add Security Headers Middleware
    app.add_middleware(
        SecurityHeadersMiddleware,
        enable_hsts=os.getenv("ENVIRONMENT") == "production",
        enable_csp=True,
        enable_permissions_policy=True
    )

    # Add CSRF Protection Middleware
    app.add_middleware(
        CSRFMiddleware,
        secure=os.getenv("ENVIRONMENT") == "production",
        samesite="strict" if os.getenv("ENVIRONMENT") == "production" else "lax"
    )

    return app