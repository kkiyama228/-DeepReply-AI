# DeepReply AI — exteraGram plugin
# AI replies in private chats and can publish short daily posts to one selected channel.
# Every generated message is clearly labeled as AI-generated.

from typing import Any, List
import requests

from base_plugin import BasePlugin, HookResult, MenuItemData, MenuItemType
from ui.settings import Header, Input, Switch, Text
from client_utils import GLOBAL_QUEUE, run_on_queue

__id__ = "deepreply_ai"
__name__ = "DeepReply AI"
__description__ = "AI replies in private chats and publishes short posts to one selected channel."
__author__ = "kkiyama228"
__version__ = "0.3.0"
__icon__ = "exteraPlugins/1"
__app_version__ = ">=12.5.1"
__sdk_version__ = ">=1.4.5.0"
__requirements__ = ["requests"]
__category__ = ["integrations", "chats", "tools"]

API_URL = "https://api.deepseek.com/chat/completions"
MODEL = "deepseek-flash"
AI_LABEL = "🤖 AI-ответ DeepReply:\n"
MAX_HISTORY_MESSAGES = 8
MAX_REPLY_CHARS = 1200
MAX_INPUT_CHARS = 6000
POST_INTERVAL_MS = 24 * 60 * 60 * 1000


class DeepReplyAIPlugin(BasePlugin):
    def on_plugin_load(self):
        self._history = {}
        self._seen = set()
        self._post_job_started = False
        self._active = True
        self.add_hook("TL_updateNewMessage")
        self.add_menu_item(
            MenuItemData(
                menu_type=MenuItemType.CHAT_ACTION_MENU,
                text="Назначить этот канал для DeepReply",
                on_click=self._select_channel,
                icon="msg_channel",
                subtext="Открой меню действий именно в нужном канале",
                priority=5,
            )
        )
        self.logger.info("DeepReply AI 0.3.0 loaded")
        self._watch_auto_publish()

    def create_settings(self) -> List[Any]:
        return [
            Header(text="Подключение DeepSeek"),
            Text(
                text=(
                    "Текст входящих личных сообщений и запросы на короткие посты "
                    "передаются сервису DeepSeek. Не используй плагин для "
                    "конфиденциальных переписок."
                ),
                red=True,
            ),
            Input(
                key="api_key",
                text="DeepSeek API key",
                default="",
                subtext="Ключ хранится в настройках приложения. Не публикуй его в GitHub и не отправляй в чат.",
            ),
            Header(text="Личные сообщения"),
            Switch(
                key="enabled",
                text="Автоответ в личных чатах",
                default=False,
                subtext="Отвечает на новые входящие текстовые сообщения в личных чатах.",
            ),
            Header(text="Публикации в канале"),
            Text(
                text=(
                    "Сначала открой нужный канал, нажми меню действий и выбери "
                    "«Назначить этот канал для DeepReply». Затем включи автопубликацию. "
                    "Плагин будет публиковать короткий пост не чаще одного раза в сутки."
                )
            ),
            Switch(
                key="auto_publish",
                text="Автоматически публиковать в выбранном канале",
                default=False,
                subtext="Темы выбирает ИИ. Обычно 2–4 предложения. Можно отключить в любой момент.",
            ),
            Text(
                text=(
                    "Каждая публикация и каждый автоответ помечаются как созданные ИИ. "
                    "Планировщик работает, пока приложение и плагин активны; Android "
                    "может остановить его в фоне."
                )
            ),
        ]

    def _select_channel(self, context):
        try:
            dialog_id = int(context.get("dialog_id") or 0)
            account = int(context.get("account") or 0)
            if dialog_id >= 0:
                self.logger.warning("DeepReply: выбранный чат не похож на канал; открой именно канал.")
                return
            self.set_setting("target_channel_id", dialog_id)
            self.set_setting("target_account", account)
            self.logger.info("DeepReply: target channel selected: %s", dialog_id)
            self._post_job_started = False
            self._start_daily_job_if_ready()
        except Exception:
            self.logger.exception("DeepReply: could not select target channel")

    def _watch_auto_publish(self):
        if not getattr(self, "_active", False):
            return
        self._start_daily_job_if_ready()
        run_on_queue(lambda: self._watch_auto_publish(), GLOBAL_QUEUE, 60000)

    def _start_daily_job_if_ready(self):
        if self._post_job_started:
            return
        if not self.get_setting("auto_publish", False):
            return
        channel_id = int(self.get_setting("target_channel_id", 0) or 0)
        account = int(self.get_setting("target_account", -1) or 0)
        api_key = str(self.get_setting("api_key", "") or "").strip()
        if channel_id >= 0 or not api_key:
            return
        self._post_job_started = True
        self.logger.info("DeepReply: daily channel publisher scheduled")
        run_on_queue(
            lambda: self._daily_publish(account),
            GLOBAL_QUEUE,
            POST_INTERVAL_MS,
        )

    def _daily_publish(self, account: int):
        self._post_job_started = False
        if not self.get_setting("auto_publish", False):
            return
        channel_id = int(self.get_setting("target_channel_id", 0) or 0)
        api_key = str(self.get_setting("api_key", "") or "").strip()
        if channel_id >= 0 or not api_key:
            self.logger.warning("DeepReply: select a channel and add API key before publishing")
            return
        try:
            answer = self._ask_deepseek(
                api_key,
                [
                    {
                        "role": "system",
                        "content": (
                            "Ты автор коротких публикаций для небольшого Telegram-канала. "
                            "Сам выбирай интересную, безопасную и разнообразную тему: "
                            "технологии, наука, повседневные наблюдения, культура, игры, "
                            "история или любопытные факты. Пиши по-русски, живо и понятно, "
                            "обычно 2–4 коротких предложения. Не делай длинные посты, "
                            "не выдумывай свежие новости и точные факты, если не уверен. "
                            "Верни только текст публикации."
                        ),
                    },
                    {"role": "user", "content": "Придумай одну новую короткую публикацию."},
                ],
                max_tokens=220,
            )
            if not answer:
                self.logger.warning("DeepReply: empty channel post; retrying tomorrow")
            else:
                self.client(account).send_text(channel_id, AI_LABEL + answer[:MAX_REPLY_CHARS])
                self.logger.info("DeepReply: daily post sent to selected channel")
        except Exception:
            self.logger.exception("DeepReply: channel publication failed")
        finally:
            self._start_daily_job_if_ready()

    def on_update_hook(self, update_name: str, account: int, update: Any) -> HookResult:
        if update_name != "TL_updateNewMessage" or not self.get_setting("enabled", False):
            return HookResult()
        try:
            message = getattr(update, "message", None)
            if message is None or bool(getattr(message, "out", False)):
                return HookResult()
            dialog_id = int(getattr(message, "dialog_id", 0) or 0)
            if dialog_id <= 0:
                return HookResult()
            body = str(getattr(message, "message", "") or "").strip()
            if not body or len(body) > MAX_INPUT_CHARS:
                return HookResult()
            message_id = int(getattr(message, "id", 0) or 0)
            key = (account, dialog_id, message_id)
            if message_id and key in self._seen:
                return HookResult()
            if message_id:
                self._seen.add(key)
                if len(self._seen) > 1500:
                    self._seen.clear()
                    self._seen.add(key)
            api_key = str(self.get_setting("api_key", "") or "").strip()
            if not api_key:
                self.logger.warning("DeepReply: add the API key in plugin settings")
                return HookResult()
            run_on_queue(lambda: self._generate_and_send(account, dialog_id, body, api_key))
        except Exception:
            self.logger.exception("DeepReply: failed to process incoming update")
        return HookResult()

    def _ask_deepseek(self, api_key: str, messages: list, max_tokens: int = 450) -> str:
        response = requests.post(
            API_URL,
            headers={
                "Authorization": "Bearer " + api_key,
                "Content-Type": "application/json",
            },
            json={
                "model": MODEL,
                "messages": messages,
                "stream": False,
                "max_tokens": max_tokens,
            },
            timeout=(10, 35),
        )
        response.raise_for_status()
        payload = response.json()
        return str(payload["choices"][0]["message"].get("content") or "").strip()

    def _generate_and_send(self, account: int, dialog_id: int, body: str, api_key: str):
        try:
            history_key = (account, dialog_id)
            history = list(self._history.get(history_key, []))
            messages = [
                {
                    "role": "system",
                    "content": (
                        "Ты — DeepReply AI, автоматический ИИ-помощник. Не скрывай, "
                        "что ты искусственный интеллект. Не утверждай, что ты человек "
                        "или владелец аккаунта. Не обещай действий от имени владельца. "
                        "Не запрашивай пароли, коды входа или платёжные данные. Если "
                        "нужно личное решение владельца, скажи, что он ответит сам. "
                        "Пиши кратко и на языке собеседника."
                    ),
                }
            ]
            messages.extend(history[-MAX_HISTORY_MESSAGES:])
            messages.append({"role": "user", "content": body})
            answer = self._ask_deepseek(api_key, messages)
            if not answer:
                self.logger.warning("DeepReply: DeepSeek returned an empty answer")
                return
            answer = answer[:MAX_REPLY_CHARS]
            self.client(account).send_text(dialog_id, AI_LABEL + answer)
            updated = history + [
                {"role": "user", "content": body},
                {"role": "assistant", "content": answer},
            ]
            self._history[history_key] = updated[-MAX_HISTORY_MESSAGES:]
        except Exception:
            self.logger.exception("DeepReply: generation or sending failed")

    def on_plugin_unload(self):
        self._active = False
        self._history = {}
        self._seen = set()
        self._post_job_started = False
