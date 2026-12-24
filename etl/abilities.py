"""What each ability is for. IDs are the ones GRID uses.

Only non-ultimate abilities a defender can still *throw* at a push count toward the
in-hand budget. Placed devices (TRAP) keep working after their charge is spent, so
they are tracked on the setup map instead of in the budget.
"""
SMOKE = {"dark-cover", "sky-smoke", "ruse", "cove", "high-tide", "nebula-dissipate", "toxic-screen",
         "poison-cloud", "cloudburst"}
STALL = {"aftershock", "fault-line", "incendiary", "snake-bite", "seize", "paint-shells", "hot-hands",
         "mosh-pit", "guided-salvo", "special-delivery", "gravnet", "slow-orb", "barrier-orb", "gravity-well",
         "nova-pulse", "relay-bolt", "saturate", "shock-bolt", "frag-ment", "meddle", "m-pulse", "undercut",
         "cascade"}
FLASH = {"flashpoint", "paranoia", "blindside", "curveball", "flash-drive", "guiding-light", "leer", "dizzy"}
RECON = {"recon-bolt", "owl-drone", "haunt", "prowler", "trailblazer", "stealth-drone", "boom-bot", "wingman",
         "zero-point"}
# Device -> how many can be out at once. Only the last N casts of a buy phase survive.
TRAP = {"trapwire": 2, "cyber-cage": 2, "spycam": 1, "turret": 1, "alarmbot": 1, "nanoswarm": 2, "trademark": 1,
        "shear": 1, "arc-rose": 1, "razorvine": 2, "sonic-sensor": 2, "barrier-mesh": 1, "toxic-screen": 1,
        "poison-cloud": 1, "gatecrash": 1, "rendezvous": 1, "chokehold": 1, "interceptor": 1}

TELEPORT = {"gatecrash", "rendezvous"}

CLASS = {**dict.fromkeys(SMOKE, "smoke"), **dict.fromkeys(STALL, "stall"),
         **dict.fromkeys(FLASH, "flash"), **dict.fromkeys(RECON, "recon")}
STOPPING = SMOKE | STALL | FLASH

# Viper's screen and orb are fuel toggles: GRID reports one charge that never runs out.
# They are always available while she lives, so they would only add a constant.
FUEL = {"toxic-screen", "poison-cloud"}
STOPPING_COUNTED = STOPPING - FUEL
