"""
BLANKPET MCP Server — Model Context Protocol for Tool Integration
=================================================================
Exposes BLANKPET's capabilities as MCP tools that AI agents can discover and call.
Pattern ported from local-MCP/server.py — FastMCP with async tools.
"""

import json
import time
import logging
from pathlib import Path
from datetime import datetime
from typing import Optional

from mcp.server.fastmcp import FastMCP

logger = logging.getLogger("blankpet.mcp")


class MCPServer:
    """MCP server exposing BLANKPET's core capabilities as tools."""

    def __init__(self, brain, memory, persona):
        self.brain = brain
        self.memory = memory
        self.persona = persona
        self.hub = None  # Set externally via set_hub()
        self.mcp = None

    def set_hub(self, hub):
        """Set the integration hub reference."""
        self.hub = hub

    def build(self, name: str = "BLANKPET") -> FastMCP:
        """Build and configure the MCP server with all tools."""
        self.mcp = FastMCP(
            name,
            instructions=(
                "BLANKPET — your personal AI companion. "
                "I have memory, personality, RAG knowledge, and learning capabilities. "
                "I can remember facts about you, search my knowledge base, "
                "switch between different personas, manage your life: calendar, "
                "reminders, tasks, health, finance, and social connections."
            ),
        )

        self._register_core_tools()
        self._register_memory_tools()
        self._register_persona_tools()
        self._register_learning_tools()
        self._register_system_tools()
        self._register_integration_tools()

        return self.mcp

    def _register_core_tools(self):
        """Core chat and query tools."""

        @self.mcp.tool()
        async def blankpet_chat(message: str, persona: str = "default") -> str:
            """Chat with BLANKPET. The primary interaction point.

            Args:
                message: Your message or question
                persona: Optional persona name (default: 'default')
            """
            # Get memory context
            memory_context = ""
            try:
                recent = self.memory.short_term.get_recent(5)
                if recent:
                    memory_context = "Recent conversation:\n" + "\n".join(
                        f"{m['role']}: {m['content'][:200]}" for m in recent
                    )
            except Exception:
                pass

            # Get RAG context
            rag_context = ""
            try:
                rag_results = await self.memory.semantic.search(message, n=3)
                if rag_results:
                    rag_context = "Relevant knowledge:\n" + "\n".join(
                        f"- {r['text'][:300]}" for r in rag_results
                    )
            except Exception:
                pass

            # Get persona context
            persona_context = self.persona.get_context(persona)

            response = await self.brain.chat_with_context(
                user_message=message,
                conversation_history=[],
                personality_context=persona_context,
                memory_context=memory_context,
                rag_context=rag_context,
            )

            # Store in short-term memory
            try:
                self.memory.short_term.add("user", message)
                self.memory.short_term.add("assistant", response)
            except Exception:
                pass

            return response

        @self.mcp.tool()
        async def blankpet_status() -> str:
            """Get BLANKPET's current status — active providers, memory stats, personality."""
            providers = self.brain.provider.get_status()
            active_providers = [p for p in providers if p["healthy"]]
            
            # Aggregate memory stats from sub-modules
            mem_parts = []
            try:
                st = self.memory.short_term.get_stats()
                mem_parts.append(f"STM:{st.get('count',0)}")
            except Exception:
                pass
            try:
                lt = self.memory.long_term.get_stats()
                mem_parts.append(f"LTM:{lt.get('facts',0)}f/{lt.get('learnings',0)}p")
            except Exception:
                pass
            try:
                sm = self.memory.semantic.get_stats()
                mem_parts.append(f"SEM:{sm.get('entries',0)}")
            except Exception:
                pass
            mem_str = " | ".join(mem_parts) if mem_parts else "N/A"

            active_persona = self.persona.active_persona if hasattr(self.persona, 'active_persona') else "default"

            lines = [
                "=== BLANKPET Status ===",
                f"Persona: {active_persona}",
                f"Providers: {len(active_providers)}/{len(providers)} healthy",
                f"Memory: {mem_str}",
                "",
                "Providers:",
            ]
            for p in providers:
                icon = "✓" if p["healthy"] else "✗"
                lines.append(f"  {icon} [{p['priority']}] {p['name']} ({p['model']})")
            return "\n".join(lines)

    def _register_memory_tools(self):
        """Memory management tools."""

        @self.mcp.tool()
        async def memory_search(query: str, limit: int = 10) -> str:
            """Search memory for relevant information.

            Args:
                query: Search query
                limit: Max results (default 10)
            """
            results = await self.memory.semantic.search(query, n=limit)
            if not results:
                return "No memories found."
            lines = [f"Found {len(results)} memories:\n"]
            for i, r in enumerate(results, 1):
                lines.append(f"{i}. [{r.get('type', 'general')}] {r['text'][:300]}")
                if r.get('timestamp'):
                    lines.append(f"   When: {r['timestamp']}")
            return "\n".join(lines)

        @self.mcp.tool()
        async def memory_remember(fact: str, category: str = "general", importance: float = 0.5) -> str:
            """Tell BLANKPET to remember an important fact about you.

            Args:
                fact: The fact to remember
                category: Category (general, preference, project, habit, contact)
                importance: Importance 0-1 (default 0.5)
            """
            try:
                await self.memory.long_term.add_fact(fact, category, importance)
                return f"Got it! I'll remember: {fact}"
            except Exception as e:
                return f"Sorry, couldn't remember that: {e}"

        @self.mcp.tool()
        async def memory_forget(query: str) -> str:
            """Forget memories matching a query.

            Args:
                query: What to forget
            """
            try:
                count = await self.memory.long_term.delete_facts(query)
                return f"Forgot {count} memories matching: {query}"
            except Exception as e:
                return f"Couldn't forget: {e}"

        @self.mcp.tool()
        async def memory_recall(category: str = "") -> str:
            """Recall everything I know about you in a category.

            Args:
                category: Category filter (general, preference, project, habit, contact)
            """
            try:
                facts = await self.memory.long_term.get_facts(category)
                if not facts:
                    return f"No memories in category '{category}'."
                lines = [f"What I know about you ({category}):\n"]
                for f in facts:
                    lines.append(f"  [{'!' * int(f.get('importance', 0.5) * 5)}] {f['fact']}")
                return "\n".join(lines[:30])
            except Exception as e:
                return f"Couldn't recall: {e}"

    def _register_persona_tools(self):
        """Persona management tools."""

        @self.mcp.tool()
        async def persona_list() -> str:
            """List all available personas/characters."""
            personas = self.persona.list_personas()
            if not personas:
                return "No personas available."
            lines = ["Available Personas:\n"]
            for p in personas:
                active = " ⬤ ACTIVE" if p.get("active") else ""
                lines.append(f"  [{p['name']}]{active}")
                lines.append(f"    {p.get('description', '')[:100]}")
            return "\n".join(lines)

        @self.mcp.tool()
        async def persona_switch(name: str) -> str:
            """Switch to a different persona/character.

            Args:
                name: Persona name to switch to
            """
            try:
                result = self.persona.activate(name)
                return f"Switched to persona: {name}\n{result.get('description', '')}"
            except Exception as e:
                return f"Couldn't switch persona: {e}"

        @self.mcp.tool()
        async def persona_info(name: str = "") -> str:
            """Get details about a persona.

            Args:
                name: Persona name (empty = current active)
            """
            info = self.persona.get_info(name) if name else self.persona.get_active_info()
            if not info:
                return "Persona not found."
            lines = [
                f"=== {info['name']} ===",
                info.get('description', ''),
                f"\nTraits: {', '.join(info.get('traits', []))}",
                f"\nStyle: {info.get('voice', {}).get('style', 'conversational')}",
            ]
            return "\n".join(lines)

    def _register_learning_tools(self):
        """Learning and profile tools."""

        @self.mcp.tool()
        async def learn_about_user() -> str:
            """Get what BLANKPET has learned about you so far."""
            try:
                profile = await self.memory.profile.get_summary()
                if not profile:
                    return "I'm still getting to know you! Tell me about yourself."
                lines = ["What I've learned about you:\n"]
                for key, val in profile.items():
                    lines.append(f"  {key.replace('_', ' ').title()}: {val}")
                return "\n".join(lines)
            except Exception as e:
                return f"Learning data unavailable: {e}"

        @self.mcp.tool()
        async def learn_summarize() -> str:
            """Generate a daily summary of what BLANKPET has learned."""
            try:
                summary = await self.memory.profile.daily_summary()
                return summary or "Nothing new learned today."
            except Exception as e:
                return f"Summary unavailable: {e}"

    def _register_system_tools(self):
        """System configuration tools."""

        @self.mcp.tool()
        async def system_providers() -> str:
            """List all configured AI providers and their health status."""
            providers = self.brain.provider.get_status()
            if not providers:
                return "No AI providers configured."
            lines = ["AI Provider Status:\n"]
            for p in providers:
                icon = "✓" if p["healthy"] else "✗"
                fallback = " [FALLBACK]" if p["is_fallback"] else ""
                lines.append(f"  {icon} [{p['priority']}] {p['name']}{fallback}")
                lines.append(f"     Model: {p['model']} | Type: {p['type']}")
                if p['consecutive_failures'] > 0:
                    lines.append(f"     Failures: {p['consecutive_failures']}")
            return "\n".join(lines)

        @self.mcp.tool()
        async def system_config(path: str = "") -> str:
            """Read BLANKPET configuration.

            Args:
                path: Config path (e.g. 'pet.name', 'brain.temperature'). Empty = all.
            """
            import os
            import json as _json
            cfg_path = Path(__file__).resolve().parent.parent / "config" / "config.json"
            if not cfg_path.exists():
                return "Config file not found."
            try:
                cfg = _json.loads(cfg_path.read_text(encoding="utf-8"))
                if path:
                    parts = path.split(".")
                    for part in parts:
                        cfg = cfg.get(part, {})
                    return _json.dumps(cfg, indent=2)
                return _json.dumps(cfg, indent=2)
            except Exception as e:
                return f"Config error: {e}"

    def _register_integration_tools(self):
        """Integration/life companion tools."""

        @self.mcp.tool()
        async def integration_briefing(moment: str = "morning") -> str:
            """Get your daily briefing — morning prep or evening review.

            Args:
                moment: 'morning' or 'evening'
            """
            if not self.hub:
                return "Integration Hub not available."
            briefing = self.hub.get_module("briefing")
            if not briefing:
                return "Briefing module not loaded."
            return await briefing.generate(moment)

        @self.mcp.tool()
        async def integration_todo_add(title: str, due_date: str = "", priority: int = 3, category: str = "general") -> str:
            """Add a task to your to-do list.

            Args:
                title: Task description
                due_date: Optional due date (YYYY-MM-DD format)
                priority: 1-5 (1=urgent, 5=low)
                category: Category (work, personal, health, finance, social)
            """
            from datetime import datetime
            import time
            todo = self.hub.get_module("todo") if self.hub else None
            if not todo:
                return "Todo module not available."
            due_ts = datetime.strptime(due_date, "%Y-%m-%d").timestamp() if due_date else 0
            tid = await todo.add_task(title=title, due_date=due_ts, priority=priority, category=category)
            return f"Task added: {title} (ID: {tid})"

        @self.mcp.tool()
        async def integration_todo_list(category: str = "") -> str:
            """List your pending tasks.

            Args:
                category: Optional category filter
            """
            todo = self.hub.get_module("todo") if self.hub else None
            if not todo:
                return "Todo module not available."
            tasks = await todo.get_pending_tasks(category)
            if not tasks:
                return "No pending tasks! 🎉"
            lines = [f"Pending tasks ({len(tasks)}):\n"]
            for t in tasks:
                prio = "🔴" if t["priority"] <= 2 else "🟡" if t["priority"] <= 3 else "🟢"
                due = f" (due: {datetime.fromtimestamp(t['due_date']).strftime('%b %d')})" if t['due_date'] else ""
                lines.append(f"  {prio} {t['title']}{due}")
            return "\n".join(lines)

        @self.mcp.tool()
        async def integration_todo_complete(task_id: str) -> str:
            """Mark a task as completed.

            Args:
                task_id: Task ID to complete
            """
            todo = self.hub.get_module("todo") if self.hub else None
            if not todo:
                return "Todo module not available."
            success = await todo.complete_task(task_id)
            return "Task completed! ✅" if success else "Task not found."

        @self.mcp.tool()
        async def integration_reminder_add(title: str, minutes_from_now: int = 15, category: str = "general", priority: int = 3) -> str:
            """Set a reminder.

            Args:
                title: What to remind about
                minutes_from_now: Minutes from now to remind
                category: Category (general, health, work, social, finance)
                priority: 1-5 (1=highest)
            """
            reminders = self.hub.get_module("reminders") if self.hub else None
            if not reminders:
                return "Reminder module not available."
            import time
            rid = await reminders.add_reminder(
                title=title,
                reminder_time=time.time() + minutes_from_now * 60,
                category=category,
                priority=priority,
            )
            return f"Reminder set for {minutes_from_now} minutes: {title}"

        @self.mcp.tool()
        async def integration_health_status() -> str:
            """Get today's health tracking summary."""
            health = self.hub.get_module("health") if self.hub else None
            if not health:
                return "Health module not available."
            today = await health.get_today_summary()
            lines = [
                "🏃 Today's Health:",
                f"  • Water: {today['water_glasses']}/{today['water_goal']} glasses",
                f"  • Stand breaks: {today['stand_count']} times",
                f"  • Exercise: {today['exercise_minutes']} min",
                f"  • Sleep: {today['sleep_hours']}h",
                f"  • Habit streak: {today['habit_streak']} days",
            ]
            return "\n".join(lines)

        @self.mcp.tool()
        async def integration_calendar_add(title: str, date: str, time_str: str = "09:00", category: str = "event") -> str:
            """Add an event to your calendar.

            Args:
                title: Event title
                date: Date (YYYY-MM-DD)
                time_str: Time (HH:MM, 24h format)
                category: Event category (event, birthday, anniversary, meeting)
            """
            from datetime import datetime
            cal = self.hub.get_module("calendar") if self.hub else None
            if not cal:
                return "Calendar module not available."
            dt = datetime.strptime(f"{date} {time_str}", "%Y-%m-%d %H:%M")
            eid = await cal.add_event(title=title, start_time=dt.timestamp(), category=category)
            return f"Event added: {title} on {date} at {time_str}"

        @self.mcp.tool()
        async def integration_calendar_today() -> str:
            """Show today's events."""
            cal = self.hub.get_module("calendar") if self.hub else None
            if not cal:
                return "Calendar module not available."
            events = await cal.get_events_today()
            if not events:
                return "Nothing scheduled today. Free day! 🎉"
            from datetime import datetime
            lines = ["📅 Today's Events:\n"]
            for e in events:
                time_str = datetime.fromtimestamp(e["start_time"]).strftime("%I:%M %p")
                lines.append(f"  • {time_str} — {e['title']}")
            return "\n".join(lines)

        @self.mcp.tool()
        async def integration_social_contacts() -> str:
            """Show contacts needing attention and upcoming birthdays."""
            social = self.hub.get_module("social") if self.hub else None
            if not social:
                return "Social module not available."
            neglected = await social.get_contacts_needing_attention()
            birthdays = await social.get_upcoming_birthdays(14)
            lines = ["👥 Social Overview:\n"]
            if birthdays:
                lines.append("🎂 Upcoming Birthdays:")
                for b in birthdays:
                    lines.append(f"  • {b['contact']} — {b['date']} (in {b['days_until']} days)")
                lines.append("")
            if neglected:
                lines.append("📞 Say Hello To:")
                for c in neglected[:5]:
                    last = c.get("last_contacted", 0)
                    days = int((time.time() - last) / 86400) if last else "?"
                    lines.append(f"  • {c['name']} — not contacted in {days} days")
            if not birthdays and not neglected:
                lines.append("All caught up on social!")
            return "\n".join(lines)

        @self.mcp.tool()
        async def integration_finance_summary() -> str:
            """Get your financial summary from FinancialPET."""
            finance = self.hub.get_module("finance") if self.hub else None
            if not finance:
                return "Finance module not available."
            summary = await finance.get_summary()
            if not summary.get("available"):
                return "FinancialPET not reachable. Is it running?"
            lines = [
                "💰 Financial Summary:",
                f"  • Net worth: ${summary.get('net_worth', 0):,.2f}",
                f"  • Income this month: ${summary.get('income_month', 0):,.2f}",
                f"  • Expenses this month: ${summary.get('expense_month', 0):,.2f}",
                f"  • Savings rate: {summary.get('savings_rate', 0):.1f}%",
            ]
            return "\n".join(lines)

    def run_stdio(self):
        """Run MCP server in stdio mode (for Claude Desktop, Cursor, etc.)."""
        if not self.mcp:
            self.build()
        self.mcp.run(transport="stdio")
        logger.info("MCP server running in stdio mode")

    def run_sse(self, port: int = 8020):
        """Run MCP server in SSE mode (for remote access)."""
        if not self.mcp:
            self.build()
        logger.info(f"MCP server starting on port {port}")
        self.mcp.run(transport="sse", port=port)

    def get_mcp(self) -> FastMCP:
        """Get the configured FastMCP instance."""
        if not self.mcp:
            self.build()
        return self.mcp
