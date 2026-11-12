# App permissions explained: what you grant and what it means

## What a permission actually is

A permission is an operating-system control that decides whether an app can ask for a category of data or hardware. On both Android and iOS the operating system, not the app, enforces the decision. Revoking a permission stops future access to that specific resource. It does not retroactively delete data the app already collected while the permission was granted.

The main permission groups are location (approximate or precise), camera, microphone, photos and media, contacts, calendar, files, Bluetooth, notifications, and activity or motion data.

## What you are agreeing to when you allow it

Allowing a permission grants access to the resource, but the app's privacy policy, not the permission dialog, describes what it does with the data and how long it keeps it. A permission prompt is a technical gate, not a full explanation of purpose. A torch app asking for contacts is technically possible but has no obvious reason to need it, which is a warning sign.

## Useful habits

1. Grant permissions when a feature needs them, not at install time. Prefer "while using the app" over "always" for location.
2. Review permissions per app in system settings every few months and revoke anything you do not recognise or need.
3. On iOS, use the App Privacy Report to see which apps accessed sensitive resources and which domains they contacted.
4. On Android, use the Privacy Dashboard to review permission use by category and revoke access in one place.
5. Prefer approximate location unless navigation requires precise location.
6. Treat photo-library access carefully: partial or selected-photo access is safer than full-library access.

## Important limitations

A permission only covers the data type the operating system guards. Without location permission an app may still infer coarse location from your IP address, your chosen language or region, or your activity inside the app. Without contacts permission it may still learn about your contacts if other people grant access and share their address books. Permission controls also do not stop tracking that happens inside a web page the app displays, because that is governed by the browser engine and cookies.

## What to do if an app asks for something unexpected

Ask what feature needs it. If the app will not work without a permission that seems unrelated to its function, consider a less invasive alternative. For an app you must keep, revoke the permission and check whether the core feature still works; many apps degrade gracefully.

Educational information only. Menu names and defaults change between Android and iOS versions, so confirm the current steps in the official platform documentation.
