// The iPhone "Check message" action (spec 003, contracts/check-message-action.md).
/** @type {import('@bacons/apple-targets/app.plugin').ConfigFunction} */
module.exports = (config) => ({
  type: 'app-intent',
  name: 'CheckMessage',
  displayName: 'Check message',
  deploymentTarget: '17.0',
  frameworks: ['AppIntents'],
  entitlements: {
    'com.apple.security.application-groups':
      config.ios.entitlements['com.apple.security.application-groups'],
  },
});
