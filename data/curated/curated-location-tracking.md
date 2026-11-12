# Location permission off: what apps can and cannot still infer

## What the location permission controls

The location permission governs access to device-derived location from GPS, Wi-Fi scanning and cell towers. When it is off, the operating system should not provide precise coordinates to the app. On modern Android and iOS you can choose approximate rather than precise location, and you can limit access to "while using the app".

## What can still be inferred without it

Turning off location permission does not make you invisible.

- **IP address.** Any online service sees the public IP address your connection uses, which maps to a city or region with varying accuracy. A VPN changes the apparent IP, but the VPN provider then sees your traffic.
- **Network details.** Wi-Fi network names, carrier information and connection type can hint at a place, especially combined with other data.
- **In-app behaviour.** Delivery addresses, saved places, searched places and content you interact with reveal location intent even without coordinates.
- **Photo metadata.** Photos can carry embedded location data if the camera app saves it. Sharing the original file can leak where it was taken; most messaging apps strip metadata, but not all.
- **Account and device signals.** Language, time zone, currency and device model narrow down where a user likely is.

## Why an app might still look like it knows where you are

It may be using IP-based geolocation, previously cached location data, or a location you supplied earlier. Advertising identifiers and probabilistic inference can also produce location-flavoured targeting without GPS. None of this is precise GPS tracking, but it can feel like it.

## Practical steps

1. Set location to "approximate" unless a feature genuinely needs precise coordinates.
2. Use "while using the app" rather than "always", and audit which apps have background location.
3. Turn on the system indicator that shows when an app is using location, and check the privacy dashboard for recent access.
4. Strip location metadata before sharing original photos, or share through an app that removes it.
5. Reset or limit your advertising identifier, and turn off ad personalisation where the platform allows it.
6. Review saved addresses and place history in the apps you use, not only the system permission.

## Important limitations

Operating-system controls reduce what an app can obtain directly. They cannot stop inference from data you voluntarily provide, nor from network-level information. If someone else has your location and shares it, or a device is shared, permission settings on one account do not protect the other person.

Educational information only. Verify current settings in the official Android and iOS documentation for your version.
