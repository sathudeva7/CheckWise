import { registerRootComponent } from 'expo';
import { AppRegistry } from 'react-native';

import App from './App';
import { surakshaIncoming, TASK_NAME } from './src/alerts/task';

// Spec 003: Android's notification listener runs this for every message from a watched app,
// also while the app is closed (modules/notification-listener IncomingMessageTaskService).
AppRegistry.registerHeadlessTask(TASK_NAME, () => surakshaIncoming);

// registerRootComponent calls AppRegistry.registerComponent('main', () => App);
// It also ensures that whether you load the app in Expo Go or in a native build,
// the environment is set up appropriately
registerRootComponent(App);
