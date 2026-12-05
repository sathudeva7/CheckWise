#!/bin/sh
# Type-checks the iPhone "Check message" action's Swift files against the iOS SDK (spec 003).
# Works with the Xcode on this Mac; the full app build needs Xcode 26 (EAS Build).
set -e
cd "$(dirname "$0")/../targets/check-message"
xcrun --sdk iphoneos swiftc -typecheck -target arm64-apple-ios17.0 *.swift
echo "[typecheck-ios-action] Swift OK"
