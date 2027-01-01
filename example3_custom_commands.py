"""
Example 3: Custom Commands
Add custom commands to extend JARVIS functionality

Uses VoiceAgent.add_custom_command() (per-instance: the global
config.COMMANDS table is never mutated). A custom ``handler`` may be
supplied for intents whose action is not a built-in ActionType.
"""

import platform

from agent import VoiceAgent


def main():
    # Create agent
    agent = VoiceAgent(name="JARVIS", use_voice=False)

    # 1) Override the built-in joke intent with a handler that tells one
    #    specific joke (the built-in tell_joke action picks at random).
    def tell_scarecrow_joke(intent_config, parameters=None):
        agent.voice_output.speak(
            "Why did the scarecrow win an award? "
            "Because he was outstanding in his field!"
        )

    agent.add_custom_command(
        intent_name="joke",
        keywords=["tell joke", "make me laugh", "funny"],
        responses=[
            "Why did the scarecrow win an award? Because he was outstanding in his field!"
        ],
        action="tell_joke",
        handler=tell_scarecrow_joke,
    )

    # 2) Add a brand-new intent with a custom handler. The action name is
    #    arbitrary here because the handler performs the work.
    def tell_system_info(intent_config, parameters=None):
        info = (
            f"System: {platform.system()} {platform.release()}. "
            f"Processor: {platform.processor() or 'unknown'}."
        )
        agent.voice_output.speak(info)

    agent.add_custom_command(
        intent_name="system_info",
        keywords=["system info", "computer info", "about this computer"],
        responses=["Here's your system information"],
        action="get_system_info",
        handler=tell_system_info,
    )

    print("\n✅ Custom commands added!")
    print("Try saying: 'tell me a joke' or 'system info'\n")

    # Start the agent
    agent.start()


if __name__ == "__main__":
    main()
