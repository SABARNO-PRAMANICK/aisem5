# Private browsing, VPNs and HTTPS: what each one actually protects

## The padlock is not a trust signal

A padlock or "secure" label means the connection is encrypted with HTTPS and the certificate matches the domain you are visiting. It does not mean the site is honest, safe, or who it claims to be. Phishing sites routinely obtain free certificates, so a padlock appears on a fake banking page exactly as it does on the real one.

What the padlock does and does not tell you:

- **Tells you:** traffic to this domain is encrypted and has not been silently modified in transit.
- **Does not tell you:** that the domain is the right one, that the operator is legitimate, or that the content is safe.
- **Does not protect you from:** a look-alike domain, a site you reached by tapping a misleading link, or malware you choose to download.

Read the domain itself, character by character, and prefer reaching sensitive services through a bookmark or by typing the address. A valid certificate on `bank-secure-login.example` proves nothing about `example`.

Browsers now often hide or de-emphasise the padlock precisely because users over-trusted it. Absence of a padlock is still a warning; presence of one is not an endorsement.

## Private or incognito browsing

Private mode stops the browser from keeping local history, cookies and form data after the window closes. It does not hide your activity from your internet provider, employer or school network, the websites you visit, or the servers you log into. It also does not stop fingerprinting, and it does not make you anonymous. Bookmarks and files you download are usually kept.

A common misconception is that private mode prevents tracking. It prevents local persistence, which is a different thing.

## HTTPS

HTTPS encrypts traffic between your browser and the website, protecting the content from being read or modified in transit by parties on the network. It does not hide which site you contacted, and it does not make the site trustworthy. A phishing site can use HTTPS. Look at the domain, not just the padlock.

## VPNs

A VPN creates an encrypted tunnel between your device and the VPN server. The website sees the VPN server's IP address instead of yours, and the network you are on cannot read the traffic inside the tunnel. The VPN provider can see your traffic metadata and, depending on configuration, more than that. Choosing a VPN is therefore choosing a different party to trust.

A VPN does not prevent cookies, fingerprinting, or tracking by logged-in accounts. It does not stop malware. It does not make you anonymous if you sign in to the same accounts.

## What hides what

- **Private mode:** hides local history from the next person using the device. Does not hide activity from networks or sites.
- **HTTPS:** hides content in transit. Does not hide the destination or guarantee legitimacy.
- **VPN:** hides your IP from destinations and hides traffic content from the local network. Shifts trust to the VPN provider.
- **Tor or similar:** designed for anonymity, with significant performance and usability trade-offs.

## Practical steps

1. Use private mode for a shared or borrowed device, and for searches you do not want in local history.
2. Check the domain and certificate details before entering credentials.
3. Use a reputable VPN when you need to protect traffic on an untrusted network, and understand that it is a trust decision.
4. Combine tools rather than relying on one: browser protections, a content blocker, and account hygiene.
5. Keep the browser and operating system updated, since many protections are version-dependent.

## Important limitations

No single tool provides anonymity. Logged-in accounts, payment details, and unique device characteristics can identify you regardless of IP address. Some networks block VPNs, and some services treat VPN traffic as higher risk.

Educational information only. Confirm current behaviour in your browser's and VPN provider's documentation.
