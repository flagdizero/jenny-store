# Home weather

The weather where the user lives, read every 30 minutes from open-meteo.com (no account).
The last reading is the app's state; `state.query` has the readings of the last days.
The place is the record "home" in `place`; until it is set the app reads Rome. When the user
moves or names their town, look up its coordinates and call place.set with id "home".
Answer weather questions from the readings; for a forecast beyond now, say the app reads
only the current weather.
