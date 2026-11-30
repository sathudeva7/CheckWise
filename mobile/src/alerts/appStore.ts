// The one store the app and the background task share, kept in the app's private documents
// folder (spec 003 research R5). Only found scams, masked waiting messages, the counter and
// settings are written here; never the text of a message that was not found to be a scam.
import { File, Paths } from 'expo-file-system';

import { createStore } from './store';

const file = new File(Paths.document, 'suraksha.json');

export const appStore = createStore({
  read: async () => (file.exists ? file.text() : null),
  write: async (data) => {
    if (!file.exists) file.create();
    await file.write(data);
  },
});
