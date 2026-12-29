# Madeira for iOS 18

This is the folder you put on GitHub. You do not need to change anything inside it.

## Put it on GitHub

1. Unzip the download. You should see this folder, named `Madeira-iOS18`.
2. Install [GitHub Desktop](https://desktop.github.com) and sign in.
3. In GitHub Desktop, choose **File → Add local repository…** and pick this folder.
4. Click **Publish repository**. Leave it **public**. A private repo often cannot run the Mac build for free.
5. On the GitHub website, open the repository, then **Actions**.
6. If GitHub asks you to turn Actions on, allow it.
7. Open **iOS IPA** and click **Run workflow**.
8. Wait until the green check appears. Open that run and download the artifact named **Madeira18-unsigned-ipa**.

## Install the IPA on your iPhone

Use SideStore, AltStore, Sideloadly, or Plume with your Apple ID. A free Apple ID lasts 7 days. Refresh it with the same app. Your games and saves stay.

The phone must be on **iOS 18**. This build does not use the iOS 26 debugger script.

The archive is the Madeira desk. It does not include Wine, FEX, or DXMT, so it will not run Windows games by itself.
