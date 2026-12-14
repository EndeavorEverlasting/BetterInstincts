// Offline interface routing prototype. No native or host effects.
// Run with node native-experience-route.cjs. Host must independently prove evidence.
function route(e){if(!e||e.explicitUser!==true)return "HOLD_EXPLICIT_USER_INTENT";if(e.intent==="browse")return "BROWSE_PUBLISHER";if(e.intent!=="open_bimm")return "HOLD_UNKNOWN_INTENT";if(!["running","stopped","not_installed"].includes(e.process))return "HOLD_PROCESS_EVIDENCE";if(e.process==="not_installed")return "INSTALL_GAME_GUIDANCE";if(e.process==="stopped")return "OFFER_EXISTING_LAUNCHER";if(e.nativeBinding===true&&e.exactBuild===true&&e.sessionBound===true)return "REQUEST_NATIVE_BIMM_OPEN";return e.desktopBimm===true?"OFFER_DESKTOP_READ_ONLY":"HOLD_NATIVE_BINDING";}
const cases=[
  [
    {},
    "HOLD_EXPLICIT_USER_INTENT"
  ],
  [
    {
      "explicitUser": true,
      "intent": "browse"
    },
    "BROWSE_PUBLISHER"
  ],
  [
    {
      "explicitUser": true,
      "intent": "open_bimm",
      "process": "unknown"
    },
    "HOLD_PROCESS_EVIDENCE"
  ],
  [
    {
      "explicitUser": true,
      "intent": "open_bimm",
      "process": "multiple"
    },
    "HOLD_PROCESS_EVIDENCE"
  ],
  [
    {
      "explicitUser": true,
      "intent": "open_bimm",
      "process": "not_installed"
    },
    "INSTALL_GAME_GUIDANCE"
  ],
  [
    {
      "explicitUser": true,
      "intent": "open_bimm",
      "process": "stopped"
    },
    "OFFER_EXISTING_LAUNCHER"
  ],
  [
    {
      "explicitUser": true,
      "intent": "open_bimm",
      "process": "running",
      "nativeBinding": true,
      "exactBuild": true,
      "sessionBound": true
    },
    "REQUEST_NATIVE_BIMM_OPEN"
  ],
  [
    {
      "explicitUser": true,
      "intent": "open_bimm",
      "process": "running",
      "nativeBinding": true,
      "exactBuild": false,
      "sessionBound": true
    },
    "HOLD_NATIVE_BINDING"
  ],
  [
    {
      "explicitUser": true,
      "intent": "open_bimm",
      "process": "running",
      "nativeBinding": true,
      "exactBuild": true,
      "sessionBound": false
    },
    "HOLD_NATIVE_BINDING"
  ],
  [
    {
      "explicitUser": true,
      "intent": "open_bimm",
      "process": "running",
      "desktopBimm": true
    },
    "OFFER_DESKTOP_READ_ONLY"
  ],
  [
    {
      "explicitUser": true,
      "intent": "install",
      "process": "running"
    },
    "HOLD_UNKNOWN_INTENT"
  ],
  [
    {
      "explicitUser": true,
      "intent": "open_bimm",
      "process": "running",
      "nativeBinding": "true",
      "exactBuild": true,
      "sessionBound": true
    },
    "HOLD_NATIVE_BINDING"
  ]
];
if(require.main===module){for(const [input,expected] of cases){const actual=route(input);if(actual!==expected)throw new Error(actual+" != "+expected);}console.log(cases.length+"/"+cases.length+" routing canaries PASS");}
module.exports={route,cases};
