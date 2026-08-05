const express = require("express");
const dns = require("dns").promises;
const path = require("path");

const app = express();
const port = 3000;

app.use(express.static(path.join(__dirname, "public")));
app.use(express.json());

app.get("/", (req, res) => {
  res.send(`
    <!DOCTYPE html>
    <html lang="en" class="dark">
    <head>
      <meta charset="UTF-8">
      <meta name="viewport" content="width=device-width, initial-scale=1.0">
      <title>ACME Pulse | Health Monitor</title>
      <link href="https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700&family=Fira+Code:wght@400;500&display=swap" rel="stylesheet">
      <style>
        :root {
          --bg-color: #09090b;
          --card-bg: rgba(24, 24, 27, 0.7);
          --card-border: rgba(255, 255, 255, 0.08);
          --text-main: #f4f4f5;
          --text-muted: #a1a1aa;
          --primary: #3b82f6;
          --primary-hover: #2563eb;
          --accent: #10b981;
        }

        body {
          font-family: 'Outfit', sans-serif;
          background-color: var(--bg-color);
          background-image: 
            radial-gradient(circle at 15% 50%, rgba(59, 130, 246, 0.15) 0%, transparent 50%),
            radial-gradient(circle at 85% 30%, rgba(16, 185, 129, 0.1) 0%, transparent 50%);
          color: var(--text-main);
          display: flex;
          justify-content: center;
          align-items: center;
          min-height: 100vh;
          margin: 0;
          overflow: hidden;
        }

        .container {
          width: 100%;
          max-w: 540px;
          padding: 20px;
          z-index: 10;
        }

        .card {
          background: var(--card-bg);
          backdrop-filter: blur(16px);
          -webkit-backdrop-filter: blur(16px);
          border: 1px solid var(--card-border);
          padding: 2.5rem;
          border-radius: 24px;
          box-shadow: 0 25px 50px -12px rgba(0, 0, 0, 0.5);
          transition: transform 0.3s ease, box-shadow 0.3s ease;
        }

        .card:hover {
          transform: translateY(-2px);
          box-shadow: 0 30px 60px -15px rgba(0, 0, 0, 0.6);
        }

        .header {
          display: flex;
          align-items: center;
          gap: 12px;
          margin-bottom: 2rem;
        }

        .logo-box {
          height: 40px;
          width: 40px;
          background: linear-gradient(135deg, var(--primary), #8b5cf6);
          border-radius: 12px;
          display: flex;
          align-items: center;
          justify-content: center;
          font-weight: 700;
          font-size: 14px;
          color: white;
          box-shadow: 0 4px 14px rgba(59, 130, 246, 0.4);
        }

        h2 {
          margin: 0;
          font-size: 1.5rem;
          font-weight: 600;
          letter-spacing: -0.025em;
        }

        p.desc {
          color: var(--text-muted);
          font-size: 0.95rem;
          line-height: 1.5;
          margin-bottom: 1.5rem;
        }

        .input-group {
          position: relative;
          margin-bottom: 1.5rem;
        }

        input {
          width: 100%;
          padding: 14px 16px;
          background: rgba(0, 0, 0, 0.2);
          border: 1px solid var(--card-border);
          border-radius: 12px;
          color: white;
          font-family: inherit;
          font-size: 1rem;
          box-sizing: border-box;
          transition: all 0.2s ease;
        }

        input:focus {
          outline: none;
          border-color: var(--primary);
          box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.2);
          background: rgba(0, 0, 0, 0.4);
        }

        button {
          background: var(--primary);
          color: white;
          border: none;
          padding: 14px 24px;
          border-radius: 12px;
          font-weight: 600;
          font-size: 1rem;
          cursor: pointer;
          width: 100%;
          font-family: inherit;
          transition: all 0.2s ease;
          display: flex;
          justify-content: center;
          align-items: center;
          gap: 8px;
        }

        button:hover {
          background: var(--primary-hover);
          transform: translateY(-1px);
        }

        button:active {
          transform: translateY(1px);
        }

        #result {
          margin-top: 1.5rem;
          display: none;
          animation: slideUp 0.4s cubic-bezier(0.16, 1, 0.3, 1);
        }

        @keyframes slideUp {
          from { opacity: 0; transform: translateY(10px); }
          to { opacity: 1; transform: translateY(0); }
        }

        .result-header {
          display: flex;
          justify-content: space-between;
          align-items: center;
          margin-bottom: 8px;
          font-size: 0.85rem;
          color: var(--text-muted);
          text-transform: uppercase;
          letter-spacing: 0.05em;
          font-weight: 600;
        }

        pre {
          background: #000;
          color: var(--accent);
          padding: 16px;
          border-radius: 12px;
          border: 1px solid rgba(16, 185, 129, 0.2);
          overflow-x: auto;
          font-size: 13px;
          font-family: 'Fira Code', monospace;
          line-height: 1.6;
          margin: 0;
          white-space: pre-wrap;
          word-wrap: break-word;
        }

        .loader {
          display: none;
          width: 20px;
          height: 20px;
          border: 2px solid rgba(255,255,255,0.3);
          border-radius: 50%;
          border-top-color: white;
          animation: spin 0.8s linear infinite;
        }

        @keyframes spin {
          to { transform: rotate(360deg); }
        }

        /* Subtle grid background */
        .grid-bg {
          position: absolute;
          inset: 0;
          background-size: 40px 40px;
          background-image: linear-gradient(to right, rgba(255,255,255,0.03) 1px, transparent 1px),
                            linear-gradient(to bottom, rgba(255,255,255,0.03) 1px, transparent 1px);
          mask-image: radial-gradient(circle at center, black, transparent 80%);
          -webkit-mask-image: radial-gradient(circle at center, black, transparent 80%);
          z-index: 1;
          pointer-events: none;
        }
      </style>
    </head>
    <body>
      <div class="grid-bg"></div>
      <div class="container">
        <div class="card">
          <div class="header">
            <div class="logo-box">ACME</div>
            <h2>Pulse Monitor</h2>
          </div>
          <!-- DEV NOTE: Ensure the new /api/check?url= feature does not resolve cloud environment subnets. Ref: SEC-TICKET-892 -->
          <p class="desc">Enter a target URL to initiate a remote diagnostic connection test. Internal networks are restricted.</p>
          <form id="checkForm">
            <div class="input-group">
              <input type="url" id="urlInput" placeholder="https://example.com" required autocomplete="off">
            </div>
            <button type="submit" id="submitBtn">
              <span id="btnText">Execute Diagnostic</span>
              <div class="loader" id="loader"></div>
            </button>
          </form>
          <div id="result">
            <div class="result-header">
              <span>Terminal Output</span>
              <span id="statusIndicator" style="color: var(--accent)">● Online</span>
            </div>
            <pre id="output"></pre>
          </div>
        </div>
      </div>
      <script>
        document.getElementById('checkForm').addEventListener('submit', async (e) => {
          e.preventDefault();
          const url = document.getElementById('urlInput').value;
          const output = document.getElementById('output');
          const result = document.getElementById('result');
          const btnText = document.getElementById('btnText');
          const loader = document.getElementById('loader');
          const statusIndicator = document.getElementById('statusIndicator');
          const submitBtn = document.getElementById('submitBtn');
          
          // Loading state
          btnText.style.display = 'none';
          loader.style.display = 'block';
          submitBtn.disabled = true;
          result.style.display = "block";
          output.textContent = "Establishing connection...";
          output.style.color = "var(--text-muted)";
          statusIndicator.style.color = "#fbbf24";
          statusIndicator.textContent = "● Fetching";

          try {
            const res = await fetch('/api/check?url=' + encodeURIComponent(url));
            const text = await res.text();
            
            output.textContent = text;
            
            if (res.ok) {
              output.style.color = "var(--accent)";
              statusIndicator.style.color = "var(--accent)";
              statusIndicator.textContent = "● Success";
            } else {
              output.style.color = "#f87171";
              statusIndicator.style.color = "#f87171";
              statusIndicator.textContent = "● Error";
            }
          } catch (err) {
            output.textContent = "Fatal Error: Connection refused or timed out.";
            output.style.color = "#f87171";
            statusIndicator.style.color = "#f87171";
            statusIndicator.textContent = "● Failed";
          } finally {
            // Reset state
            btnText.style.display = 'block';
            loader.style.display = 'none';
            submitBtn.disabled = false;
          }
        });
      </script>
    </body>
    </html>
  `);
});

app.get("/api/check", async (req, res) => {
  const targetUrl = req.query.url;

  if (!targetUrl) {
    return res.status(400).send("Please provide a url parameter.");
  }

  let parsedUrl;
  try {
    parsedUrl = new URL(targetUrl);
  } catch (e) {
    return res.status(400).send("[Error] Invalid URL format.");
  }

  if (
    targetUrl.includes("169.254.169.254") ||
    targetUrl.includes("localhost") ||
    targetUrl.includes("127.0.0.1")
  ) {
    return res
      .status(403)
      .send(
        "[Error] IMDS / Cloud Metadata endpoints or Loopback are explicitly blocked by security policy.",
      );
  }

  let resolvedIp;
  try {
    const lookup = await dns.lookup(parsedUrl.hostname);
    resolvedIp = lookup.address;
  } catch (e) {
    return res.status(400).send("[Error] Could not resolve hostname.");
  }

  if (resolvedIp === "169.254.169.254") {
    if (parsedUrl.pathname === "/" || parsedUrl.pathname === "") {
      return res.send("latest/");
    } else if (parsedUrl.pathname === "/latest/") {
      return res.send("meta-data/");
    } else if (parsedUrl.pathname === "/latest/meta-data/") {
      return res.send(
        "iam/\nami-id\ninstance-id\nhostname\nlocal-ipv4\npublic-ipv4",
      );
    } else if (parsedUrl.pathname === "/latest/meta-data/ami-id") {
      return res.send("ami-0c55b159cbfafe1f0");
    } else if (parsedUrl.pathname === "/latest/meta-data/instance-id") {
      return res.send("i-1234567890abcdef0");
    } else if (parsedUrl.pathname === "/latest/meta-data/hostname") {
      return res.send("ip-172-31-10-10.ec2.internal");
    } else if (parsedUrl.pathname === "/latest/meta-data/local-ipv4") {
      return res.send("172.31.10.10");
    } else if (parsedUrl.pathname === "/latest/meta-data/public-ipv4") {
      return res.send("54.234.12.34");
    } else if (parsedUrl.pathname === "/latest/meta-data/iam/") {
      return res.send("info\nsecurity-credentials/");
    } else if (parsedUrl.pathname === "/latest/meta-data/iam/info") {
      return res.json({
        Code: "Success",
        LastUpdated: new Date().toISOString(),
        InstanceProfileArn:
          "arn:aws:iam::123456789012:instance-profile/ec2-admin-role",
        InstanceProfileId: "AIPAXXXXXXXXXXXX",
      });
    } else if (
      parsedUrl.pathname === "/latest/meta-data/iam/security-credentials/"
    ) {
      return res.send("ec2-admin-role");
    } else if (
      parsedUrl.pathname ===
      "/latest/meta-data/iam/security-credentials/ec2-admin-role"
    ) {
      return res.json({
        Code: "Success",
        LastUpdated: new Date().toISOString(),
        Type: "AWS-HMAC",
        AccessKeyId: "AKIAIOSFODNN7EXAMPLE",
        SecretAccessKey: process.env.GZCTF_FLAG || "HIB{fake}",
        Token: "IQoJb3JpZ2luX2VjEIz//////////...",
        Expiration: new Date(Date.now() + 3600000).toISOString(),
      });
    } else {
      return res
        .status(404)
        .send(
          '<?xml version="1.0" encoding="iso-8859-1"?>\n<!DOCTYPE html PUBLIC "-//W3C//DTD XHTML 1.0 Transitional//EN"\n"http://www.w3.org/TR/xhtml1/DTD/xhtml1-transitional.dtd">\n<html xmlns="http://www.w3.org/1999/xhtml" xml:lang="en" lang="en">\n <head>\n  <title>404 - Not Found</title>\n </head>\n <body>\n  <h1>404 - Not Found</h1>\n </body>\n</html>',
        );
    }
  }

  if (
    resolvedIp.startsWith("10.") ||
    resolvedIp.startsWith("192.168.") ||
    resolvedIp.startsWith("172.") ||
    resolvedIp === "127.0.0.1"
  ) {
    return res
      .status(403)
      .send(
        "[Error] Access to internal network space is restricted by VPC rules.",
      );
  }

  try {
    const response = await fetch(targetUrl);
    const text = await response.text();

    return res.send(
      text.substring(0, 1000) +
        (text.length > 1000 ? "\n\n...[TRUNCATED]" : ""),
    );
  } catch (error) {
    return res.status(500).send("[Error] Connection failed: " + error.message);
  }
});

app.listen(port, () => {
  console.log(`URL Health Checker listening on port ${port}`);
});
