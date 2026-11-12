# Account security: unique passwords, MFA and passkeys

## Passwords

Reusing a password is the single biggest account risk, because a breach at one service lets attackers try the same credentials elsewhere. Use a unique password for every account, generated and stored by a password manager. Length matters more than complexity rules; a long random password is stronger than a short one with symbols.

If you must remember one, use a long passphrase for your password manager's master password, and never reuse it. Check whether a password manager is protected by a strong master password and, where available, a second factor.

## Multi-factor authentication

MFA adds a second proof, such as a code from an app, a hardware key, or a prompt on a trusted device. Not all factors are equal:

- **Passkeys and hardware security keys (FIDO2):** phishing-resistant, because they are bound to the real site's origin.
- **Authenticator apps (TOTP):** strong against password leaks, but a user can still be tricked into typing a code into a fake site.
- **SMS or voice codes:** better than nothing, but vulnerable to SIM swap, interception and social engineering.
- **Email codes:** only as strong as the email account they arrive in.

Prefer passkeys where a service supports them, then app-based codes, then SMS.

## Passkeys

A passkey replaces the password with a cryptographic key pair held by your device and unlocked by biometrics or a device PIN. The private key does not leave the device, and the login is bound to the legitimate domain, which blocks classic phishing. Passkeys can sync through a platform account or stay on a single device. Keep a recovery method and, if offered, register more than one device.

## Practical checklist

1. Use a password manager and let it generate unique passwords.
2. Turn on MFA for email, banking, and any account that can reset other accounts. Email first.
3. Prefer passkeys, then authenticator apps, then SMS.
4. Save recovery codes offline and store them where you can find them without the account.
5. Review active sessions and connected apps monthly; remove anything unfamiliar.
6. Keep recovery email and phone numbers current.
7. Update devices and apps, since many attacks exploit known flaws.
8. Never approve an MFA prompt you did not initiate. Repeated prompts mean someone has your password.

## Important limitations

MFA protects the login, not the account's content after a session is stolen, and not a malicious app you authorise. Recovery flows are often the weakest link, so treat recovery email and phone as high-value accounts. No setup removes risk entirely.

Educational information only. Feature availability differs by service and region.
