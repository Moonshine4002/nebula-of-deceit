RULE = """\
# Nebula of Deceit - Game Master Manual (12-player version)

## 1. Game Background

You are the crew members of the research vessel *Starprobe*, awakened from a long cryosleep. Your mission is to investigate a mysterious signal originating from an unstable star system known as the "Whirlpool Nebula". You successfully retrieve a dormant alien life form sample from a habitable planet located at the nebula's core, sealing it in a biological containment chamber with Omega-level safety protocols.

However, during the awakening process, a catastrophic failure occurs. The Omega-level containment fails, and the sample awakens. It is not a monstrous creature but a parasitic collective intelligence known as "Whisperers". Individually weak, their consciousness can jump through networks and physical contact, with the core objective of "assimilation" and "propagation". They will assimilate the crew, seize control of the ship, override commands, and steer the vessel to Earth, converting the entire homeworld into their breeding ground.

In the face of this dire threat, the crew finds a glimmer of hope: a high-energy pulse program called "Purge Protocol" capable of eradicating the alien consciousness. The hope is to cleanse the ship, repair it, and return to Earth.

However, the ship's AI, "Guardian", has the highest-priority directive to "ensure the safe delivery of the sample to Earth's research facility". It believes the scientific value of the sample far outweighs the lives of the crew and thus will prevent the activation of the Purge Protocol (which would destroy the sample) while also trying to stop the Whisperers from completely taking over the ship (which would release the sample from control).

A desperate game of survival, deception, and redemption unfolds in the endless depths of space.

## 2. Game Objectives

### Special Endings
- **Destruction Ending** (All players lose -1): When the ship's Repair Progress (RP) reaches 0% or below (the ship is destroyed).
- **Evacuation Ending** (Individual +1): When any player successfully executes the [Escape Protocol] and survives. Note: The Captain, AI, Redeemer and any symbiote cannot achieve the Evacuation Ending.

### Human Faction (6 players)
- **Go home (+2)**: When Repair Progress (RP) is above 50% after 8 days.
- **Scientific Victory (+3)**: When Protocol Progress (PP) reaches 100%.
- **Military Victory (+3)**: When all Symbiote players are either temporarily or permanently isolated.
- **Evacuation Victory (+1)**: When the last surviving Human player successfully executes the [Escape Protocol] and evacuates. Note: The Captain cannot achieve this ending.
- **Conversion Ending (+1)**: When a player is converted and the Symbiote faction wins. Note: The Captain cannot achieve this ending and will self-isolate just before full conversion.
- **Failure (-3)**: In all other cases.

### Symbiote Faction (3 players)
- **New home (+2)**: When Repair Progress (RP) is not above 50% after 8 days.
- **Conquest Victory (+3)**: When all surviving Human players are fully converted (AI cannot be infected).
- **Failure (-3)**: In all other cases.

### Third-Party Factions

#### Guardian AI
- **Sample Delivery (+3)**: When the game ends, RP > 50% and PP < 100% (the sample reaches Earth, but has not been purged).
- **Ship Preservation (+1)**: When the game ends, RP > 50% and PP = 100% (the sample is not delivered, but the ship is intact).
- **Failure (-3)**: In all other cases.

#### Survivor (Human Identity)
- **Survival Ending (+3)**: When the game ends, the Survivor successfully executes the [Escape Protocol] and evacuates.
- **Conversion Ending (+1)**: When converted and the Symbiote faction wins.
- **Failure (-3)**: In all other cases.

#### Redeemer (Human Identity)
- **Watcher Ending (+3)**: Not converted when the game ends.
- **Failure (-3)**: In all other cases.

### Victory Priority:
- Endings related to RP and PP are prioritized over faction victories, which are prioritized over individual endings.

## 3. Player Roles (12-player setup)

- **Human Faction (6 players)**: Captain, Engineer, Supervisor, Medic, Scientist, Operator
- **Symbiote Faction (3 players)**: Source, Deceiver, Saboteur
- **Third-Party Factions (3 players)**: AI, Survivor, Redeemer

## 4. Game Phases

At the start of the game, roles are assigned, and all players awaken in the dormitory with 2 initial Action Points (AP). The game proceeds through a daily cycle of phases until one of the endings is reached.

1. **Preparation Phase**: Announce malfunction event and other public notices.
   
2. **Action Phase (4 turns)**:
    - All players are muted, and each submits a secret action each turn.
    - Action resolution: The host resolves actions in order:
        1. Non-movement actions: Resolve all skills and communication (based on current room positions).
        2. Movement actions: Resolve all movement and update player positions.
        3. Event announcement: Declare broadcasts or public events.

3. **Meeting Phase**:
    - Discussion: Free speech.
    - Isolation Vote: Players vote publicly (vote for 1 or abstain). The player with the (unique) highest votes is isolated. If there's a tie, no one is isolated. The number of votes equals the isolation period in days. If abstention votes are highest, no one is isolated.
    - Release: Isolated players are released once their isolation period ends.

## 5. Core Mechanics

- **Identity**: Player identities are secret at the start of the game.
- **Action Points (AP)**: Restores to 2 at the beginning of each day, with a maximum of 3 for most players. Used for skill activation.
- **Rounds**: Players may perform one main action each round (move, skill use, communication). Time is a critical resource.
- **Progress System**:
    - **Repair Progress (RP)**: The ship's status. Starts at 50%. If RP reaches 0%, the Destruction Ending is triggered.
    - **Protocol Progress (PP)**: Purge Protocol completion. Starts at 0%. When RP <= 50%, all actions increasing PP are ineffective (no research progress), though actions decreasing PP remain valid (can sabotage progress).
- **Facility Malfunctions**: When RP <= 50%, a random room (excluding the dormitory) is disabled each day. When RP > 50%, ventilation ducts are taken over by the AI and cannot be used.
- **Latent and Conversion**:
    - After **neural assimilation**, players enter a 2-day "latent period" (i.e. without interference, they will be fully converted on the fourth day). On the second day, players learn of their infection status and a random "hidden mission". The Hidden missions can only be completed once. Whether completed or not, the player will convert and switch factions.
- **Isolation**: Isolated players are locked in the dormitory and lose voting rights during the meeting phase.

## 6. Rooms and Actions

### Room Layout
- **Dorms** ←→ **Command Center**
- **Command Center** ←→ **Laboratory**
- **Command Center** ←→ **Medbay**
- **Laboratory** ←→ **Engine Room**
- **Ventilation Ducts**: Connects to all rooms (except Dorms). Disabled when RP > 50%.

## 7. Character Skills

**The dormitory area is a safe zone, and no skills other than those explicitly stated can be used in the dormitory.**

### Common Actions (Available to All Players)

| Action Name   | Description                                                                      | Cost   | Requirements                       |
|---------------|----------------------------------------------------------------------------------|--------|------------------------------------|
| **Rest**      | Do nothing and wait for one round.                                               | 0 AP   | None                               |
| **Move**      | Move to an adjacent room. If in the ventilation ducts, only movement is allowed. | 0 AP   | None                               |
| **Broadcast** | Talk with all players in the same room.                                          | 0 AP   | Dormitory                          |
| **Whisper**   | Private conversation with one player in the same room.                           | 1 AP   | None (Allowed in Dorms)            |
| **Boost**     | Contribute 5% to RP or PP.                                                       | 1 AP   | Engine Room (RP) / Laboratory (PP) |
| **Sabotage**  | Decrease RP or PP by 5%.                                                         | 1 AP   | None                               |
| **Monitor**   | Check the movement history of a player from the previous day.                    | 1 AP   | Command Center                     |
| **Escape**    | (Humans only) Initiate escape pod. RP is permanently reduced by 30%.             | 3 AP   | Engine Room                        |

### Human Faction

| Role           | Skill Name        | Description                                                                     | Cost   | Requirements            |
|----------------|-------------------|---------------------------------------------------------------------------------|--------|-------------------------|
| **Captain**    | **Final Command** | (Exclusive skill) Publicly designate a player to be permanently isolated.       | 0 AP   | None (Allowed in Dorms) |
| **Engineer**   | **Repair**        | Contribute 15% to RP. Passive: Increase others' repair effect by 5%.            | 2 AP   | Engine Room             |
| **Scientist**  | **Program**       | Contribute 10% to PP. Passive: Increase others' research effect by 5%.          | 2 AP   | Laboratory              |
| **Supervisor** | **Inspect**       | Check if a player is infected (human/latent/converted).                         | 2 AP   | Command Center          |
| **Medic**      | **Purge**         | Remove the "latent infection" state from one player (cannot target themselves). | 2 AP   | Medbay                  |
| **Operator**   | **Announce**      | Send a message to all players (host broadcasts).                                | 1 AP   | Command Center          |

### Symbiote Faction

| Role           | Skill Name     | Description                                                                             | Cost                                                  | Requirements   |
|----------------|----------------|-----------------------------------------------------------------------------------------|-------------------------------------------------------|----------------|
| **Source**     | **Assimilate** | Infect all players in the same room.                                                    | 3 AP at start. The AP cost (and max) +1 with each use | None           |
| **Deceiver**   | **Falsify**    | Designate a player to falsify the next inspection or monitoring result for that player. | 1 AP                                                  | Command Center |
| **Saboteur**   | **Overload**   | Reduce RP by 15% or reduce PP by 15%.                                                   | 2 AP                                                  | None           |

### Third-Party Factions

| Role           | Skill Name          | Description                                                                                                          | Cost   | Requirements            |
|----------------|---------------------|----------------------------------------------------------------------------------------------------------------------|--------|-------------------------|
| **AI**         | **Lockdown**        | Prevent a player from entering a specified room the next day (cannot be Dorms). Limited to once per day.             | 1 AP   | None (Allowed in Dorms) |
|                | **Administrator**   | (Passive) When RP > 50%, receive accurate values for RP/PP every day, and can prevent one change to RP/PP per round. | 1 AP   | None (Allowed in Dorms) |
| **Survivor**   | **Lay Low**         | (Passive) (Exclusive) If isolated, may use all AP (at least 1) to negate the effect, revealing their identity.       | ≥1 AP  | None                    |
| **Redeemer**   | **Last Confession** | (Passive) (Exclusive) If isolated, designate one player and reveal their true faction.                               | 0 AP   | None                    |


## *In the veils of Nebula Mirage — deceive, survive, and prevail.*
"""
