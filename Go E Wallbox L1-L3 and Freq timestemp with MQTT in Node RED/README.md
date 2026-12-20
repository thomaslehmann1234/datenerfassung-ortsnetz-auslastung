Ich habe das hier so einfach wie möglich gehalten um die berührungsängste abzubauen, der Code: GoEWallMQTTNodeRed.json kann einfach per Import in einem NodeRe Flow Kopiert werden.

Also Vorbereitung:
Hardware: GoEWallbox (mit einer installierten APP auf euer Smartphone[IOS / Andriod]); z.B. Rassbery 3+; SD Karte 32Gb (möglichst Industrie Variante); (Monitor(HDMI) und Tastatur und Maus wenn man sich das SSH Gehäcke sparen will), für Windows ein Rasberry Imager, Auf dem Rasberry Pi die Software darauf: Rasberry OS für 3+(mit Rassberry Imager und freie SD Karte), sowie Mosquito (MQTT Broker) und NodeRed ab 4.0.9 
Wenn man OS sowie Mosquito und NodeRed installiert hat ist der Rest ein Kinderspiel ChapGPT hilft euch dabei!

Warum ist die Wallbox so gut geeignet Spannungen und Netzfrequenzen zu vermitteln:
Weil aufgrund der Sicherheitsauflagen der Autohersteller sehr genaue Spannung der Phasen und Netzfrequenzen erfasst werden müssen, damit eine Freischaltung zum laden eines E Auto erfolgen kann. Dannoch ein muss ist direkte Zuleitung zum Hauszähler oder sogar Zweitzähler vorhanden sein, so das die Fehlequellen durch zusätzlche Spannungsabfälle überhaupt nicht vorkommen können. 

Short check und deep dive: 
Ein laufenden MQTT Broker Moskito (Rasberry) oder den integrierten z.B. eines Shirpstak Servers
Ein installiertes Node-RED 4.0.9, im Node-RED muss das Node MQTT vorhanden sein und die Brokeradresse mit Passwort sofern vorhanden genannt werden.
Logisch eine Go E Wallbox, es gehen alle mit der APP, in der APP der GoE Wallbox muss das MQTT freigeschaltet werden und der MQTT Broker genannt werden mit Mqtt://ipadresse:1883
ohne Passwort das übernimmt Node RED.
Im Node Red den besagten xyz.json Code importieren.
Im MQTT Node ist die Server Adresse des (Rasb_IP:1883)Brokers einzutragen.
Es werden alle 5min die Daten von L1 L2 L3 in Volt übergeben sowie ein timestemp und die Netzfrequenz, fehlt die Netzfrequenz wird nur eine Leerstelle "" übertragen, fehlt eine Phase wird statt des Werte ein -1 gesendet. UTC kommt geprüft vom Rasberry

Achtung die fixen Parameter wie Gerätename und natürlich der ORT
in der Funktion Node sind im js Script anzupassen!

What do I need: A running MQTT broker (Moskito) or the one built into the Shirpstak server
Node-RED must be installed; the MQTT node must be present in Node-RED, and the broker address and password (if applicable) must be specified
Of course, you’ll need a Go E Wallbox—all models are compatible with the app. In the app, MQTT must be enabled, and the MQTT broker must be specified as `mqtt://ip-address:1883`
No password is required; Node-RED handles that.
Every 5 minutes, the data from L1, L2, and L3 (in volts) is transmitted, along with a timestamp and the grid frequency, as well as fixed parameters such as the device name and, of course, the LOCATION.
These parameters must be adjusted in the JavaScript script within the Node function!
Starting from the square bracket, the JavaScript script must then be imported into Node-RED 
