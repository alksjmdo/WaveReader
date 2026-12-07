# 03: Translation Engine + settings (DeepL key, Target Language, engine)

**What to build:** A settings page and a **Translation Engine** adapter. The user enters their own DeepL key (stored encrypted at rest), picks the **Target Language** (default 简体中文 / zh-CN), sees source language auto-detected, selects the engine (DeepL now; LLM reserved), and can test the connection.

**Blocked by:** 02

**Status:** ready-for-agent

- [ ] Settings page offers Translation Engine, DeepL key, and Target Language
- [ ] The DeepL key is stored locally and encrypted; it is never logged or sent anywhere except the service
- [ ] Target Language defaults to zh-CN; source language is auto-detected per **Paper**
- [ ] A "test connection" action validates the key against DeepL and reports success or failure
- [ ] A missing or invalid key produces a clear, recoverable error
- [ ] The engine adapter interface exists with a DeepL implementation and a reserved LLM slot
