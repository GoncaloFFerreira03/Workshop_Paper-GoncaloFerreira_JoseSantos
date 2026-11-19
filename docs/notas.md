Determinístico (S1)
Ferramenta	O que faz	Nota
Presidio (Microsoft)	Deteta e anonimiza PII (regex + NER), com reconhecedores personalizados	A sugerida; boa base
detect-secrets / gitleaks / TruffleHog	Detetam credenciais e chaves	Complementam o Presidio, que é fraco em segredos
Philter (UCSF)	Desidentificação de notas clínicas (PHI)	Pensado para saúde: interessante para o vosso caso
medspaCy / scispaCy	NLP clínico: reconhece doenças, medicamentos e secções clínicas	Ajudam a detetar termos clínicos sensíveis, que o Presidio não apanha
Regex + listas de palavras-chave próprias	Feito por vocês	Simples e totalmente controlado
Semântico (S2), modelos que correm no Ollama ou localmente
Ferramenta	O que faz	Nota
Llama Guard 3 (1B)	Classificador de segurança de pedidos e respostas	Pequeno, existe no Ollama (llama-guard3:1b)
Granite Guardian (IBM)	Classificador de riscos, aceita critérios personalizados	Existe no Ollama
ShieldGemma (Google)	Classificador de políticas de conteúdo	Existe no Ollama
Qwen3Guard	Classificador de segurança	Confirmem se há versão para o Ollama
Prompt Guard 2 (Meta)	Deteta injeção e jailbreak (muito pequeno, corre na CPU)	Útil sobretudo no input
Um LLM genérico com a política no prompt	O “juiz” com a política e o papel	O mais flexível para políticas por papel