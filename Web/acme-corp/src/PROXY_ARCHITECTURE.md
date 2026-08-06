# Architecture Notes: Internal Proxy & JWT Authentication

## Authentication Flow
We have recently migrated to a JWT-based authentication system for the admin portal. 
The gateway (Next.js middleware) intercepts all requests to `/admin` and performs the following checks:
1. It looks for a valid JWT in the `session` cookie.
2. It verifies the signature using our internal secret key (which was thankfully removed from the source code in a recent security sweep - SEC-402).
3. If the token is valid and contains `role: 'admin'`, the request is allowed through.

## Subrequest Bypass (Internal Communication)
For internal microservices, the proxy uses a strict bypass mechanism. If an internal service needs to reach the admin API, it sends a specific header. 
Our middleware relies on `req.headers.get("x-internal-subrequest") === "1"`. 

**WARNING to DevOps:** 
Do not expose this header to the public internet! Any request hitting the edge load balancer must have this header stripped. If an attacker manages to spoof this header, they can completely bypass the JWT validation step. 

*Drafted by: Security Team*
