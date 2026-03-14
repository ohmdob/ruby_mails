# DNS Configuration for rubyclaw.tech Mailserver

## Required DNS Records

Add these records to your DNS provider (Hostinger):

### 1. A Records
```
mail.rubyclaw.tech     A     72.60.198.251
```

### 2. MX Records (Mail Exchanger)
```
rubyclaw.tech          MX    10 mail.rubyclaw.tech
```

### 3. SPF Record (Sender Policy Framework)
```
rubyclaw.tech          TXT   "v=spf1 mx a:mail.rubyclaw.tech ip4:72.60.198.251 ~all"
```

### 4. DKIM Record (DomainKeys Identified Mail)
After running `./setup.sh gen-dkim`, check `config/opendkim/keys/rubyclaw.tech/mail.txt`:
```
mail._domainkey.rubyclaw.tech    TXT    "v=DKIM1; k=rsa; p=MIGfMA0GCSqGSIb3DQEBAQUAA4GNADCBiQKBgQC..."
```

### 5. DMARC Record (Domain-based Message Authentication)
```
_dmarc.rubyclaw.tech    TXT    "v=DMARC1; p=quarantine; rua=mailto:postmaster@rubyclaw.tech; ruf=mailto:postmaster@rubyclaw.tech; sp=quarantine; adkim=r; aspf=r"
```

### 6. Reverse DNS (PTR)
Set PTR record at Hostinger:
```
72.60.198.251    PTR    mail.rubyclaw.tech
```

## Full DNS Zone Example

```
; A Records
rubyclaw.tech.              3600    IN    A       72.60.198.251
mail.rubyclaw.tech.         3600    IN    A       72.60.198.251

; MX Records
rubyclaw.tech.              3600    IN    MX      10 mail.rubyclaw.tech.

; SPF Record
rubyclaw.tech.              3600    IN    TXT     "v=spf1 mx a:mail.rubyclaw.tech ip4:72.60.198.251 ~all"

; DKIM Record (example - use actual key from setup)
mail._domainkey.rubyclaw.tech.  3600    IN    TXT     "v=DKIM1; k=rsa; p=MIGfMA0GCSqGSIb3DQEBAQUAA4GNADCBiQKBgQC..."

; DMARC Record
_dmarc.rubyclaw.tech.       3600    IN    TXT     "v=DMARC1; p=quarantine; rua=mailto:postmaster@rubyclaw.tech"
```

## Verification Commands

```bash
# Check MX records
dig MX rubyclaw.tech

# Check SPF record
dig TXT rubyclaw.tech | grep spf

# Check DKIM record
dig TXT mail._domainkey.rubyclaw.tech

# Check DMARC record
dig TXT _dmarc.rubyclaw.tech

# Test mail server connection
nc -vz mail.rubyclaw.tech 25
nc -vz mail.rubyclaw.tech 587
nc -vz mail.rubyclaw.tech 993
```

## Email Client Settings

### IMAP (Incoming)
- **Server**: mail.rubyclaw.tech
- **Port**: 993
- **Security**: SSL/TLS
- **Authentication**: Normal password

### SMTP (Outgoing)
- **Server**: mail.rubyclaw.tech
- **Port**: 587
- **Security**: STARTTLS
- **Authentication**: Normal password
