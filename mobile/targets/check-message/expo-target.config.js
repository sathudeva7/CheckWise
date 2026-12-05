// The iPhone "Check message" action (spec 003, contracts/check-message-action.md).
// Every file in this folder goes into the extension: the Swift sources, and the generated
// filter.js, notice-strings.json and api.json written by scripts/sync-ios-resources.mjs.
/** @type {import('@bacons/apple-targets/app.plugin').ConfigFunction} */
module.exports = (config) => ({
  type: 'app-intent',
  name: 'CheckMessage',
  displayName: 'Check message',
  deploymentTarget: '17.0',
  frameworks: ['AppIntents', 'JavaScriptCore', 'UserNotifications', 'Security'],
  entitlements: {
    'com.apple.security.application-groups':
      config.ios.entitlements['com.apple.security.application-groups'],
    // The device token is shared with the app through this keychain group (data-model.md).
    'keychain-access-groups': config.ios.entitlements['keychain-access-groups'],
  },
});
