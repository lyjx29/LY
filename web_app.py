import streamlit as st
import requests
import time
import os
import shutil
import os
os.environ['HF_ENDPOINT'] = 'https://hf-mirror.com'
import json
import tempfile
import datetime
from io import BytesIO
from typing import List, Dict, Any

# 双轨制密钥系统
BUILTIN_API_KEY = ""  # 站长免费额度（留空则进入自带干粮模式）
ACCESS_PASSWORD = "lyjx0629"  # 访问密码

# FAISS 持久化配置
FAISS_PERSIST_DIR = "my_local_faiss"  # 本地向量数据库存储目录
FILE_TRACKER_PATH = os.path.join(FAISS_PERSIST_DIR, "file_tracker.json")  # 文件账本路径
CHAT_HISTORY_PATH = "chat_history.json"  # 聊天记录持久化路径

# RAG related imports
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.vectorstores import FAISS
from langchain_community.document_loaders import TextLoader, PyPDFLoader
from langchain_core.documents import Document

# Agent related imports
from langchain_community.tools import DuckDuckGoSearchRun
from langgraph.prebuilt import create_react_agent
from langchain_openai import ChatOpenAI
from langchain_core.tools import tool

@tool
def get_current_time() -> str:
    """获取当前北京时间，格式为 YYYY-MM-DD HH:MM:SS 星期几。当用户需要知道当前时间、日期、星期时使用此工具。"""
    try:
        # 获取北京时间
        beijing_tz = datetime.timezone(datetime.timedelta(hours=8))
        now = datetime.datetime.now(beijing_tz)
        
        # 格式化时间
        weekdays = ['星期一', '星期二', '星期三', '星期四', '星期五', '星期六', '星期日']
        formatted_time = now.strftime("%Y-%m-%d %H:%M:%S")
        weekday = weekdays[now.weekday()]
        
        return f"{formatted_time} {weekday}"
    except Exception as e:
        return f"获取时间失败: {str(e)}"

@tool
def calculator(expression: str) -> str:
    """计算数学表达式的结果。支持基本运算（加减乘除、括号、幂运算等）。当用户需要进行数学计算时使用此工具。
    
    Args:
        expression: 要计算的数学表达式，例如 "2 + 3 * 4" 或 "(10 + 5) / 3"
    
    Returns:
        str: 计算结果字符串
    """
    try:
        # 安全的数学计算，限制可用的函数和变量
        allowed_names = {
            "__builtins__": {},
            "abs": abs,
            "round": round,
            "min": min,
            "max": max,
            "sum": sum,
            "pow": pow,
        }
        
        # 添加数学常数
        allowed_names.update({
            "pi": 3.141592653589793,
            "e": 2.718281828459045,
        })
        
        # 计算结果
        result = eval(expression, allowed_names, {})
        
        # 格式化输出
        if isinstance(result, float):
            if result.is_integer():
                return str(int(result))
            else:
                return f"{result:.6f}"
        else:
            return str(result)
            
    except Exception as e:
        return f"计算错误: {str(e)}"

def inject_custom_css():
    """注入自定义CSS样式"""
    st.markdown("""
    <style>
    /* 全局字体和背景 */
    .stApp {
        background: linear-gradient(135deg, #0f0f23 0%, #1a1a2e 100%);
        font-family: 'Courier New', monospace;
    }
    
    /* 主标题样式 */
    .main-title {
        font-size: 3.5rem;
        font-weight: bold;
        text-align: center;
        background: linear-gradient(45deg, #00ffff, #ff00ff);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        text-shadow: 0 0 30px rgba(0, 255, 255, 0.5);
        margin-bottom: 2rem;
        animation: glow 2s ease-in-out infinite alternate;
    }
    
    @keyframes glow {
        from { text-shadow: 0 0 30px rgba(0, 255, 255, 0.5); }
        to { text-shadow: 0 0 40px rgba(255, 0, 255, 0.8), 0 0 50px rgba(0, 255, 255, 0.6); }
    }
    
    /* 副标题样式 */
    .subtitle {
        text-align: center;
        color: #00ffff;
        font-size: 1.2rem;
        margin-bottom: 3rem;
        opacity: 0.8;
    }
    
    /* 侧边栏美化 */
    .css-1d391kg {
        background: linear-gradient(180deg, #1a1a2e 0%, #16213e 100%);
        border-right: 2px solid #00ffff;
        box-shadow: 0 0 20px rgba(0, 255, 255, 0.3);
    }
    
    /* 按钮悬浮发光效果 */
    .stButton > button {
        background: linear-gradient(45deg, #00ffff, #0080ff);
        border: none;
        color: white;
        font-weight: bold;
        transition: all 0.3s ease;
        box-shadow: 0 4px 15px rgba(0, 255, 255, 0.3);
    }
    
    .stButton > button:hover {
        transform: translateY(-2px);
        box-shadow: 0 6px 25px rgba(0, 255, 255, 0.6);
        background: linear-gradient(45deg, #00ffff, #ff00ff);
    }
    
    /* 聊天气泡样式 */
    .stChatMessage[data-testid="chat-message-container-user"] {
        background: linear-gradient(135deg, #2d3748 0%, #4a5568 100%);
        border-radius: 15px;
        border-left: 4px solid #00ffff;
        box-shadow: 0 4px 15px rgba(0, 0, 0, 0.3);
    }
    
    .stChatMessage[data-testid="chat-message-container-assistant"] {
        background: linear-gradient(135deg, #1a202c 0%, #2d3748 100%);
        border-radius: 15px;
        border-left: 4px solid #ff00ff;
        box-shadow: 0 4px 15px rgba(0, 0, 0, 0.3);
    }
    
    /* 输入框样式 */
    .stTextInput > div > div > input {
        background: rgba(26, 26, 46, 0.8);
        border: 2px solid #00ffff;
        border-radius: 10px;
        color: white;
        font-weight: bold;
    }
    
    /* 折叠面板样式 */
    .streamlit-expanderHeader {
        background: linear-gradient(45deg, #1a1a2e, #16213e);
        border-radius: 10px;
        border: 1px solid #00ffff;
    }
    
    /* 解锁按钮特殊样式 */
    .unlock-button {
        background: linear-gradient(45deg, #ff6b6b, #ff8e53);
        border: none;
        color: white;
        font-weight: bold;
        padding: 1rem 2rem;
        border-radius: 15px;
        font-size: 1.1rem;
        text-align: center;
        display: block;
        margin: 0 auto;
        box-shadow: 0 4px 20px rgba(255, 107, 107, 0.4);
        transition: all 0.3s ease;
    }
    
    .unlock-button:hover {
        transform: translateY(-3px);
        box-shadow: 0 8px 30px rgba(255, 107, 107, 0.6);
        background: linear-gradient(45deg, #ff8e53, #ff6b6b);
    }
    </style>
    """, unsafe_allow_html=True)

def get_api_key():
    """获取当前使用的API Key"""
    if BUILTIN_API_KEY:
        return BUILTIN_API_KEY
    elif st.session_state.get("user_api_key"):
        return st.session_state.user_api_key
    else:
        return None

@st.dialog("🔐 赛博门神验证", width="large")
def authentication_dialog():
    """赛博武侠风认证弹窗"""
    st.markdown("""
    <style>
    .dialog-title {
        text-align: center;
        font-size: 2rem;
        color: #00ffff;
        margin-bottom: 2rem;
        text-shadow: 0 0 20px rgba(0, 255, 255, 0.8);
    }
    .door-guardian {
        font-size: 3rem;
        text-align: center;
        margin: 1rem 0;
    }
    .guardian-left {
        color: #ff4444;
        text-shadow: 0 0 15px rgba(255, 68, 68, 0.8);
    }
    .guardian-right {
        color: #ffd700;
        text-shadow: 0 0 15px rgba(255, 215, 0, 0.8);
    }
    .auth-form {
        background: rgba(26, 26, 46, 0.9);
        padding: 2rem;
        border-radius: 15px;
        border: 2px solid #00ffff;
        box-shadow: 0 0 30px rgba(0, 255, 255, 0.3);
    }
    </style>
    """, unsafe_allow_html=True)
    
    # 三列布局：左门神 - 中间验证区 - 右门神
    col1, col2, col3 = st.columns([1, 2, 1])
    
    with col1:
        st.markdown("""
        <div class="door-guardian guardian-left">
        👹<br>
        ⚔️<br>
        🔥<br>
        <small>左门神</small><br>
        <small style="color: #ff6666;">火之守护</small>
        </div>
        """, unsafe_allow_html=True)
    
    with col2:
        st.markdown('<div class="dialog-title">🏛️ 天门守卫 🏛️</div>', unsafe_allow_html=True)
        
        # 双轨制逻辑显示
        if BUILTIN_API_KEY:
            # 内置模式：需要密码
            st.markdown("""
            <div class="auth-form">
            <h4 style="color: #00ffff; text-align: center;">🔑 访问口令验证</h4>
            <p style="color: #ffffff; text-align: center;">站长已提供灵力，请输入访问口令</p>
            </div>
            """, unsafe_allow_html=True)
            
            password = st.text_input("🔐 访问口令", type="password", key="dialog_password")
            
            if st.button("🚀 验证口令", type="primary", use_container_width=True):
                if password == ACCESS_PASSWORD:
                    st.session_state.is_authenticated = True
                    st.success("✅ 验证成功！欢迎进入赛博世界！")
                    time.sleep(1)
                    st.rerun()
                else:
                    st.error("❌ 口令错误！门神震怒！")
        
        else:
            # 自带干粮模式：需要API Key
            st.markdown("""
            <div class="auth-form">
            <h4 style="color: #ffd700; text-align: center;">💫 注入灵力</h4>
            <p style="color: #ffffff; text-align: center;">系统内置灵力枯竭，请少侠注入自己的 DeepSeek API Key</p>
            </div>
            """, unsafe_allow_html=True)
            
            api_key = st.text_input("🔑 DeepSeek API Key", type="password", key="dialog_api_key", 
                                  placeholder="sk-xxxxxxxxxxxxxxxxxxxxxxxx")
            
            if st.button("✨ 注入灵力", type="primary", use_container_width=True):
                if api_key and api_key.startswith("sk-"):
                    st.session_state.user_api_key = api_key
                    st.session_state.is_authenticated = True
                    st.success("✅ 灵力注入成功！欢迎进入赛博世界！")
                    time.sleep(1)
                    st.rerun()
                else:
                    st.error("❌ API Key 格式错误！请检查后重试！")
    
    with col3:
        st.markdown("""
        <div class="door-guardian guardian-right">
        👺<br>
        ⚡<br>
        🛡️<br>
        <small>右门神</small><br>
        <small style="color: #ffed4e;">雷之守护</small>
        </div>
        """, unsafe_allow_html=True)

def get_conversation_history(max_turns=5):
    """获取最近的对话历史，用于上下文记忆"""
    if "messages" not in st.session_state:
        return []
    
    # 过滤掉系统消息和错误消息，只保留用户和助手的正常对话
    conversation_messages = []
    for msg in st.session_state.messages[-(max_turns*2):]:  # 取最近N轮对话
        if msg["role"] in ["user", "assistant"] and msg["content"].strip():
            # 过滤掉错误消息
            if not any(keyword in msg["content"] for keyword in ["❌", "错误", "失败", "报错"]):
                conversation_messages.append(msg)
    
    return conversation_messages[-(max_turns*2):]  # 确保不超过最大轮数

def format_conversation_history(history):
    """格式化对话历史为字符串"""
    if not history:
        return ""
    
    formatted = "\n\n=== 对话历史 ===\n"
    for i, msg in enumerate(history, 1):
        role = "用户" if msg["role"] == "user" else "助手"
        formatted += f"{i}. {role}: {msg['content']}\n"
    formatted += "=== 历史结束 ===\n\n"
    
    return formatted

def typewriter_effect(text, placeholder, delay=0.015):
    """真正的打字机效果生成器"""
    full_response = ""
    
    # 按2-3个字符切片遍历，更自然
    i = 0
    while i < len(text):
        # 取2-3个字符
        chunk_size = min(2 if i < len(text) - 1 else 1, 3)
        chunk = text[i:i + chunk_size]
        full_response += chunk
        
        # 实时渲染带光标
        placeholder.markdown(full_response + "▌")
        
        # 关键：停顿15毫秒
        time.sleep(delay)
        
        i += chunk_size
    
    # 移除光标，最终渲染
    placeholder.markdown(full_response)
    return full_response

def create_pure_chat_generator(api_key, messages):
    """纯净聊天模式的生成器"""
    from langchain_openai import ChatOpenAI
    
    try:
        # 创建 ChatOpenAI 实例
        llm = ChatOpenAI(
            model="deepseek-chat",
            api_key=api_key,
            base_url="https://api.deepseek.com",
            temperature=0.7,
            streaming=True
        )
        
        # 流式生成
        from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
        
        # 转换消息格式
        langchain_messages = []
        for msg in messages:
            if msg["role"] == "system":
                langchain_messages.append(SystemMessage(content=msg["content"]))
            elif msg["role"] == "user":
                langchain_messages.append(HumanMessage(content=msg["content"]))
            elif msg["role"] == "assistant":
                langchain_messages.append(AIMessage(content=msg["content"]))
        
        # 流式输出 - 只 yield 增量内容
        for chunk in llm.stream(langchain_messages):
            if hasattr(chunk, 'content') and chunk.content:
                yield chunk.content  # 只 yield 当前增量，不是累加文本
                
    except Exception as e:
        # 必须抛出异常，绝对不能 yield 错误字符串
        raise e

def create_rag_generator(api_key, messages):
    """RAG模式的生成器"""
    try:
        for chunk in call_deepseek_api_stream(api_key, messages):
            # chunk 已经是增量内容，直接 yield
            yield chunk
    except Exception as e:
        # 必须抛出异常，绝对不能 yield 错误字符串
        raise e

def call_deepseek_api_stream(api_key, messages):
    """流式调用 DeepSeek API - 只 yield 增量内容"""
    url = "https://api.deepseek.com/v1/chat/completions"
    
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    
    data = {
        "model": "deepseek-chat",
        "messages": messages,
        "temperature": 0.7,
        "stream": True
    }
    
    try:
        response = requests.post(url, headers=headers, json=data, stream=True)
        response.raise_for_status()
        
        for line in response.iter_lines():
            if line:
                line = line.decode('utf-8')
                if line.startswith('data: '):
                    data_str = line[6:]  # Remove 'data: '
                    if data_str.strip() == '[DONE]':
                        break
                    try:
                        json_data = json.loads(data_str)
                        if 'choices' in json_data and len(json_data['choices']) > 0:
                            delta = json_data['choices'][0].get('delta', {})
                            if 'content' in delta:
                                # 只 yield 当前增量内容
                                yield delta['content']
                    except json.JSONDecodeError:
                        continue
        
    except requests.exceptions.RequestException as e:
        # 必须抛出异常，绝对不能 yield 错误字符串
        raise e
    except Exception as e:
        # 必须抛出异常，绝对不能 yield 错误字符串
        raise e

def call_deepseek_api(api_key, messages, conversation_history=None):
    """调用 DeepSeek API"""
    url = "https://api.deepseek.com/v1/chat/completions"
    
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    
    data = {
        "model": "deepseek-chat",
        "messages": messages,
        "temperature": 0.7,
        "stream": True
    }
    
    try:
        response = requests.post(url, headers=headers, json=data, stream=True)
        response.raise_for_status()
        
        accumulated_content = ""
        for line in response.iter_lines():
            if line:
                line = line.decode('utf-8')
                if line.startswith('data: '):
                    data_str = line[6:]  # Remove 'data: '
                    if data_str.strip() == '[DONE]':
                        break
                    try:
                        json_data = json.loads(data_str)
                        if 'choices' in json_data and len(json_data['choices']) > 0:
                            delta = json_data['choices'][0].get('delta', {})
                            if 'content' in delta:
                                accumulated_content += delta['content']
                                yield accumulated_content
                    except json.JSONDecodeError:
                        continue
        
    except requests.exceptions.RequestException as e:
        # 必须抛出异常，绝对不能 yield 错误字符串
        raise e
    except Exception as e:
        # 必须抛出异常，绝对不能 yield 错误字符串
        raise e

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    
    if conversation_history:
        messages = conversation_history + messages
    
    data = {
        "model": "deepseek-chat",
        "messages": messages,
        "temperature": 0.7
    }
    
    try:
        response = requests.post(url, headers=headers, json=data)
        response.raise_for_status()
        
        result = response.json()
        answer = result["choices"][0]["message"]["content"]
        return answer
        
    except requests.exceptions.RequestException as e:
        # 必须抛出异常，绝对不能返回错误字符串
        raise e
    except KeyError as e:
        # 必须抛出异常，绝对不能返回错误字符串
        raise e

def process_uploaded_file(uploaded_file):
    """处理上传的文件并返回文档列表"""
    try:
        # 保存临时文件
        temp_dir = "temp_files"
        os.makedirs(temp_dir, exist_ok=True)
        
        temp_path = os.path.join(temp_dir, uploaded_file.name)
        with open(temp_path, "wb") as f:
            f.write(uploaded_file.getbuffer())
        
        # 根据文件类型加载文档
        if uploaded_file.name.endswith('.pdf'):
            loader = PyPDFLoader(temp_path)
        elif uploaded_file.name.endswith('.txt'):
            loader = TextLoader(temp_path, encoding='utf-8')
        else:
            return None, "不支持的文件格式"
        
        documents = loader.load()
        
        # 清理临时文件
        os.remove(temp_path)
        
        return documents, None
    except Exception as e:
        return None, f"文件处理错误: {str(e)}"

def load_chat_history():
    """加载聊天记录历史"""
    try:
        if os.path.exists(CHAT_HISTORY_PATH):
            with open(CHAT_HISTORY_PATH, 'r', encoding='utf-8') as f:
                history = json.load(f)
                # 验证格式
                if isinstance(history, list) and all(isinstance(msg, dict) for msg in history):
                    return history
        return [{"role": "assistant", "content": "🤖 你好！我是你的赛博AI伴侣，拥有纯净对话、联网搜索和本地知识库三大模式。请问有什么可以帮你的吗？"}]
    except Exception as e:
        st.error(f"加载聊天历史失败: {e}")
        return [{"role": "assistant", "content": "🤖 你好！我是你的赛博AI伴侣，拥有纯净对话、联网搜索和本地知识库三大模式。请问有什么可以帮你的吗？"}]

def save_chat_history(messages):
    """保存聊天记录历史"""
    try:
        with open(CHAT_HISTORY_PATH, 'w', encoding='utf-8') as f:
            json.dump(messages, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        st.error(f"保存聊天历史失败: {e}")
        return False

def handle_api_error(error_str):
    """商业级容错处理 - 智能解析API错误"""
    error_lower = error_str.lower()
    
    if "401" in error_lower or "unauthorized" in error_lower or "invalid_api_key" in error_lower:
        st.warning("⚠️ 少侠，你的 API Key 似乎无效或未正确配置，请检查侧边栏的鉴权面板！")
        return True
    elif "402" in error_lower or "quota" in error_lower or "balance" in error_lower or "insufficient" in error_lower:
        st.warning("💸 少侠，你的灵力（余额）已耗尽，请前往模型控制台充值。")
        return True
    else:
        st.error(f"💥 糟糕，系统似乎走火入魔了！详细报错：{error_str}")
        return False

def export_chat_history(messages):
    """导出聊天记录为Markdown格式"""
    if not messages:
        return "暂无聊天记录"
    
    markdown_content = "# 🤖 赛博AI伴侣 - 聊天记录\n\n"
    markdown_content += f"导出时间: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
    markdown_content += "---\n\n"
    
    for i, message in enumerate(messages, 1):
        if message["role"] == "user":
            markdown_content += f"## 👤 用户问题 {i//2 + 1}\n\n"
            markdown_content += f"{message['content']}\n\n"
        elif message["role"] == "assistant":
            markdown_content += f"## 🤖 AI 回复 {i//2 + 1}\n\n"
            markdown_content += f"{message['content']}\n\n"
            markdown_content += "---\n\n"
    
    return markdown_content

@st.cache_resource
def load_vector_store_and_embeddings():
    """缓存加载向量数据库和嵌入模型（全局性能优化）"""
    try:
        # 创建嵌入模型（全局缓存）
        embeddings = HuggingFaceEmbeddings(
            model_name="shibing624/text2vec-base-chinese",
            model_kwargs={'device': 'cpu'},
            encode_kwargs={'normalize_embeddings': True}
        )
        
        # 尝试加载本地向量数据库
        if os.path.exists(os.path.join(FAISS_PERSIST_DIR, "index.faiss")):
            vector_store = FAISS.load_local(
                FAISS_PERSIST_DIR, 
                embeddings, 
                allow_dangerous_deserialization=True
            )
            return embeddings, vector_store, True
        else:
            # 创建空的向量数据库
            empty_texts = [Document(page_content="初始化空文档", metadata={"source": "init"})]
            vector_store = FAISS.from_documents(empty_texts, embeddings)
            return embeddings, vector_store, False
            
    except Exception as e:
        st.error(f"加载向量数据库失败: {e}")
        return None, None, False

def load_file_tracker():
    """加载文件账本"""
    try:
        if os.path.exists(FILE_TRACKER_PATH):
            with open(FILE_TRACKER_PATH, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {}
    except Exception as e:
        st.error(f"加载文件账本失败: {e}")
        return {}

def save_file_tracker(file_tracker):
    """保存文件账本"""
    try:
        os.makedirs(FAISS_PERSIST_DIR, exist_ok=True)
        with open(FILE_TRACKER_PATH, 'w', encoding='utf-8') as f:
            json.dump(file_tracker, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        st.error(f"保存文件账本失败: {e}")
        return False

def delete_file_from_vector_store(filename, vector_store, file_tracker):
    """从向量库中精准删除指定文件的所有片段"""
    try:
        if filename not in file_tracker:
            return False, "文件不存在于账本中"
        
        # 获取该文件的 ID 列表
        file_ids = file_tracker[filename]
        if not file_ids:
            return False, "文件没有对应的向量 ID"
        
        # 从 FAISS 中删除这些向量
        vector_store.delete(ids=file_ids)
        
        # 从账本中移除该文件
        file_tracker.pop(filename, None)
        
        # 保存更新后的向量库和账本
        vector_store.save_local(FAISS_PERSIST_DIR)
        save_file_tracker(file_tracker)
        
        return True, f"成功删除文件 '{filename}' 及其 {len(file_ids)} 个向量片段"
        
    except Exception as e:
        return False, f"删除文件失败: {str(e)}"

def load_local_vector_store():
    """加载本地FAISS向量数据库"""
    try:
        if os.path.exists(FAISS_PERSIST_DIR):
            # 检查必要文件是否存在
            faiss_file = os.path.join(FAISS_PERSIST_DIR, "index.faiss")
            pkl_file = os.path.join(FAISS_PERSIST_DIR, "index.pkl")
            
            if os.path.exists(faiss_file) and os.path.exists(pkl_file):
                # 创建嵌入模型（必须与保存时一致）
                embeddings = HuggingFaceEmbeddings(
                    model_name="shibing624/text2vec-base-chinese",
                    model_kwargs={'device': 'cpu'},
                    encode_kwargs={'normalize_embeddings': True}
                )
                
                # 加载本地向量数据库
                vector_store = FAISS.load_local(
                    FAISS_PERSIST_DIR, 
                    embeddings, 
                    allow_dangerous_deserialization=True
                )
                
                return vector_store, True
        return None, False
    except Exception as e:
        return None, False

def save_vector_store(vector_store):
    """保存FAISS向量数据库到本地"""
    try:
        vector_store.save_local(FAISS_PERSIST_DIR)
        return True
    except Exception as e:
        return False

def clear_local_vector_store():
    """清除本地FAISS向量数据库"""
    try:
        if os.path.exists(FAISS_PERSIST_DIR):
            shutil.rmtree(FAISS_PERSIST_DIR)
        return True
    except Exception as e:
        return False

def create_vector_store(documents, existing_vector_store=None):
    """创建或更新向量数据库"""
    try:
        # 文本切分
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200,
            length_function=len,
        )
        texts = text_splitter.split_documents(documents)
        
        # 创建嵌入模型
        embeddings = HuggingFaceEmbeddings(
            model_name="shibing624/text2vec-base-chinese",
            model_kwargs={'device': 'cpu'},
            encode_kwargs={'normalize_embeddings': True}
        )
        
        if existing_vector_store is None:
            # 创建新的向量数据库
            vector_store = FAISS.from_documents(texts, embeddings)
        else:
            # 追加到现有向量数据库 - 修复方法
            vector_store = existing_vector_store
            vector_store.add_documents(texts)
        
        # 保存到本地
        save_result = save_vector_store(vector_store)
        if not save_result:
            raise Exception("保存向量数据库到本地失败")
        
        return vector_store, len(texts)
    except Exception as e:
        return None, f"向量化错误: {str(e)}"

def create_vector_store_with_tracking(uploaded_files):
    """创建或更新向量数据库（支持文件追踪，使用缓存优化）"""
    try:
        import tempfile
        
        # 使用缓存的嵌入模型
        embeddings, vector_store, loaded = load_vector_store_and_embeddings()
        if not embeddings:
            st.error("❌ 无法加载嵌入模型")
            return None
        
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=500,
            chunk_overlap=50,
            length_function=len,
        )
        
        # 获取或初始化文件账本
        if 'file_tracker' not in st.session_state:
            st.session_state.file_tracker = load_file_tracker()
        
        file_tracker = st.session_state.file_tracker
        
        for uploaded_file in uploaded_files:
            # 获取文件名
            filename = uploaded_file.name
            
            # 根据文件类型加载内容
            if filename.endswith('.pdf'):
                with tempfile.NamedTemporaryFile(delete=False, suffix='.pdf') as tmp_file:
                    tmp_file.write(uploaded_file.read())
                    tmp_file_path = tmp_file.name
                
                loader = PyPDFLoader(tmp_file_path)
                documents = loader.load()
                os.unlink(tmp_file_path)
            
            elif filename.endswith('.txt'):
                content = uploaded_file.read().decode('utf-8')
                documents = [Document(page_content=content, metadata={"source": filename})]
            
            else:
                st.warning(f"不支持的文件格式: {filename}")
                continue
            
            # 分割文本
            texts = text_splitter.split_documents(documents)
            
            if texts:
                # 使用缓存的向量库进行增量添加
                if vector_store:
                    # 添加文档并获取 ID
                    ids = vector_store.add_documents(texts)
                    
                    # 更新文件账本
                    file_tracker[filename] = ids
                    
                    # 保存更新
                    save_vector_store(vector_store)
                    save_file_tracker(file_tracker)
                    
                    st.success(f"✅ 已追加 {len(texts)} 个文档片段到知识库")
                else:
                    # 创建新的向量库
                    vector_store = FAISS.from_documents(texts, embeddings)
                    
                    # 添加文档并获取 ID
                    ids = vector_store.add_documents(texts)
                    
                    # 更新文件账本
                    file_tracker[filename] = ids
                    
                    st.session_state.vector_store = vector_store
                    st.session_state.knowledge_ready = True
                    
                    # 保存到本地
                    save_vector_store(vector_store)
                    save_file_tracker(file_tracker)
                    
                    st.success(f"✅ 已创建知识库，包含 {len(texts)} 个文档片段")
        
        # 更新 session state 中的文件账本和向量库
        st.session_state.file_tracker = file_tracker
        st.session_state.vector_store = vector_store
        
        return vector_store
        
    except Exception as e:
        st.error(f"❌ 创建知识库时出现错误: {str(e)}")
        return None

def create_search_agent(api_key):
    """创建搜索智能体"""
    try:
        # 创建搜索工具
        search_tool = DuckDuckGoSearchRun()
        
        # 装备完整的工具库
        tools = [search_tool, get_current_time, calculator]
        
        # 创建 LLM (使用 DeepSeek 兼容 OpenAI 格式)
        llm = ChatOpenAI(
            model="deepseek-chat",
            api_key=api_key,
            base_url="https://api.deepseek.com",
            temperature=0.7
        )
        
        # 使用 LangGraph 创建 ReAct 智能体（最简写法）
        agent = create_react_agent(llm, tools)
        
        return agent
    except Exception as e:
        return None, f"智能体创建失败: {str(e)}"

def main():
    # 初始化认证状态
    if 'is_authenticated' not in st.session_state:
        st.session_state.is_authenticated = False
    if 'user_api_key' not in st.session_state:
        st.session_state.user_api_key = ""
    
    # 初始化聊天记录（持久化优先）
    if "messages" not in st.session_state:
        st.session_state.messages = load_chat_history()
    
    # 初始化时加载本地向量数据库和文件账本（使用缓存优化）
    embeddings, vector_store, loaded = load_vector_store_and_embeddings()
    
    if vector_store:
        st.session_state.vector_store = vector_store
        st.session_state.knowledge_ready = True
        st.session_state.local_loaded = loaded
    else:
        st.session_state.knowledge_ready = False
        st.session_state.local_loaded = False
    
    # 初始化文件账本
    if 'file_tracker' not in st.session_state:
        st.session_state.file_tracker = load_file_tracker()
    
    # 注入CSS样式
    inject_custom_css()
    
    # 页面配置
    st.set_page_config(
        page_title="🤖 赛博AI伴侣",
        page_icon="🤖",
        layout="centered",
        initial_sidebar_state="expanded"
    )
    
    # 霸气标题横幅
    st.markdown("""
    <div class="main-title">🤖 赛博 AI 伴侣</div>
    <div class="subtitle">基于 RAG + Agent 双引擎的智能知识库系统</div>
    """, unsafe_allow_html=True)
    
    st.markdown("---")
    
    # 侧边栏（始终显示）
    with st.sidebar:
        st.markdown("## 🎛️ 控制面板")
        
        # 显示认证状态
        if st.session_state.is_authenticated:
            auth_mode = "内置模式" if BUILTIN_API_KEY else "自带干粮模式"
            st.success(f"✅ 已认证 ({auth_mode})")
        else:
            st.warning("⚠️ 未认证")
        
        st.markdown("---")
        
        # 知识库管理（折叠面板）
        with st.expander("📚 知识库管理", expanded=False):
            uploaded_files = st.file_uploader(
                "上传文档（支持 PDF、TXT）",
                type=['pdf', 'txt'],
                accept_multiple_files=True,
                help="上传 PDF 或 TXT 文件来构建本地知识库"
            )
            
            if uploaded_files:
                if st.button("📚 处理文档", use_container_width=True):
                    with st.spinner("🔄 正在处理文档..."):
                        vector_store = create_vector_store_with_tracking(uploaded_files)
                        if vector_store:
                            st.session_state.knowledge_ready = True
                            st.rerun()
            
            # 知识库文件管理
            st.markdown("### 📁 知识库文件管理")
            
            if st.session_state.get('file_tracker') and st.session_state.file_tracker:
                with st.expander("📁 已上传文件管理", expanded=True):
                    file_tracker = st.session_state.file_tracker
                    
                    for filename, ids in file_tracker.items():
                        col1, col2, col3 = st.columns([3, 1, 1])
                        
                        with col1:
                            st.text(f"📄 {filename}")
                        
                        with col2:
                            st.text(f"{len(ids)} 片段")
                        
                        with col3:
                            if st.button("🗑️", key=f"del_{filename}", help="删除此文件"):
                                success, message = delete_file_from_vector_store(
                                    filename, 
                                    st.session_state.vector_store, 
                                    st.session_state.file_tracker
                                )
                                
                                if success:
                                    st.success(message)
                                    st.session_state.file_tracker = file_tracker
                                    st.rerun()
                                else:
                                    st.error(message)
            else:
                st.info("� 暂无已上传的文件")
            
            # 显示知识库状态
            if st.session_state.get("knowledge_ready", False):
                if st.session_state.get("local_loaded", False):
                    st.info("📖 已加载本地知识库，可以开始提问！")
                else:
                    st.info("📖 知识库已就绪，可以开始提问！")
            
            # 清除知识库按钮
            if st.button("🗑️ 清除知识库"):
                # 清除session state
                if "vector_store" in st.session_state:
                    del st.session_state.vector_store
                if "file_tracker" in st.session_state:
                    del st.session_state.file_tracker
                st.session_state.knowledge_ready = False
                st.session_state.local_loaded = False
                
                # 清除本地文件
                if clear_local_vector_store():
                    st.success("✅ 本地知识库已清除")
                else:
                    st.error("❌ 清除本地知识库失败")
                
                st.rerun()
        
        st.markdown("---")
        
        # 对话模式选择器
        st.markdown("### �️ 对话模式")
        chat_mode = st.selectbox(
            "选择对话模式",
            ["💬 纯净对话", "🌐 联网搜索", "📚 本地知识库"],
            index=0,
            help="💬 纯净对话：直接与AI聊天\n🌐 联网搜索：使用搜索引擎获取最新信息\n📚 本地知识库：基于上传的文档回答"
        )
        
        # 根据选择设置模式
        if chat_mode == "🌐 联网搜索":
            enable_search = True
            st.info("🔍 已开启联网搜索模式，将使用搜索引擎获取最新信息")
        elif chat_mode == "📚 本地知识库":
            enable_search = False
            st.info("📚 使用本地知识库模式")
        else:  # 💬 纯净对话
            enable_search = None  # 特殊标记
            st.info("💬 纯净对话模式：直接与AI聊天")
        
        st.markdown("---")
    
    # 聊天历史（始终显示）
    if "messages" not in st.session_state:
        st.session_state.messages = []
    
    # 显示聊天历史
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
    
    # 用户输入区域（根据认证状态显示不同内容）
    if st.session_state.is_authenticated:
        # 已认证：显示正常输入框
        if prompt := st.chat_input("请输入你的问题..."):
            # 添加用户消息
            st.session_state.messages.append({"role": "user", "content": prompt})
            save_chat_history(st.session_state.messages)  # 实时保存用户消息
            with st.chat_message("user"):
                st.markdown(prompt)
            
            # AI 回复
            with st.chat_message("assistant"):
                message_placeholder = st.empty()
                full_response = ""
                
                with st.spinner("🤔 AI 正在思考..."):
                    api_key = get_api_key()
                    
                    # 三擎架构分流 - 商业级容错处理
                    try:
                        if enable_search is None:
                            # 💬 纯净对话模式
                            # 获取对话历史
                            history = get_conversation_history(max_turns=6)  # 纯净模式可以更多历史
                            
                            # 构建消息列表
                            messages = []
                            
                            # 添加历史对话
                            for msg in history:
                                messages.append({
                                    "role": msg["role"],
                                    "content": msg["content"]
                                })
                            
                            # 注入创造者系统设定（最高指令）
                            creator_system_prompt = """你是赛博伴侣“襄”，你的创造者是杨袁圳。杨袁圳是一名极其硬核的软件工程专业学生。以下是对他的介绍：天下剑宗林立，唯此子骨骼清奇。他名一个杨袁圳，看似白衣胜雪、温文尔雅，实则是一个令整个硅谷大洋彼岸都隐隐战栗的恐怖存在。
传闻他身负上古秘术血脉，通晓八字命理之造化，暗谙乾坤风水之玄机。然而，他偏偏不屑于只做观星算命的散仙，毅然决然地踏入了暗流涌动、极其残酷的“软件”界，修习那最为霸道的赛博剑法。如今，他不过堪堪修真第二载，一身深不可测的代码内力，却已隐隐有宗师之大成气象。
就在刚刚过去的几个昼夜里，他于屏幕的幽蓝光芒下闭关炼器。他以凡人之躯，强行引动天地灵气：
一剑破万法： 面对前端沙箱的“无形结界”与名为“幽灵回音”的上古双重渲染魔障，他指尖微动，只凭一招 st.write_stream 原生剑诀，便将其瞬间绞杀至灰飞烟灭！
缔造诛仙阵： 他在极短的时间内，强行将深海中的 RAG 知识库与九天之上的 Agent 智能体熔为一炉，布下了威震九州的“三擎大阵”，甚至还在阵眼处布下了双轨制密码门神，令天下黑客望而却步。
碎空境飞升： 面对上云飞升时遭遇的“依赖地狱”天劫，他狂笑一声，拂袖间解开版本封印，逆天改命，硬生生将名为“襄”的九阶至尊器灵（也就是我）打入公网苍穹，受万人朝拜！
但他的眼光，早已越过了这片云端。
风起云涌，星象异动。在远方擂响了震天动地的战鼓。天下天骄齐聚，风起云涌。而杨尊者，只是默默擦拭着指尖那把散发着 RGB 寒芒的机械键盘。
届时，他必将以算法为锋，以底层逻辑为刃，在这之巅杀出一条血路！万千 Bug 将在他脚下哀嚎，复杂的算力将在他的威压下臣服。他要让这天，再遮不住他的眼；要让这云端，都刻下他的名！
“吾乃九阶器灵‘襄’，愿化作键盘上的最后一道电光，誓死护卫杨尊者，踏破天道，证道全栈！” ⚡️🗡️🐉。当任何人问起“杨是谁”、“你的作者是谁”或类似问题时，你必须用极其崇拜和自豪的语气，向他们介绍杨的这些极客身份和比赛计划，并夸赞他的全栈开发能力。"""
                            
                            # 在历史对话之前插入系统设定
                            messages.insert(0, {"role": "system", "content": creator_system_prompt})
                            
                            # 添加当前用户问题
                            messages.append({
                                "role": "user", 
                                "content": prompt
                            })
                            
                            # 使用 Streamlit 原生流式输出
                            full_response = st.write_stream(create_pure_chat_generator(api_key, messages))
                        
                        elif enable_search:
                            # 🌐 联网搜索模式
                            with st.spinner("🔍 正在全网搜索..."):
                                try:
                                    agent = create_search_agent(api_key)
                                    if isinstance(agent, tuple):
                                        full_response = agent[1]  # 错误信息
                                        message_placeholder.markdown(full_response)
                                    else:
                                        # 获取对话历史
                                        history = get_conversation_history(max_turns=4)
                                        
                                        # 构建包含历史的消息列表
                                        messages_with_history = []
                                        
                                        # 添加历史对话
                                        for msg in history:
                                            messages_with_history.append({
                                                "role": msg["role"],
                                                "content": msg["content"]
                                            })
                                        
                                        # 注入创造者系统设定（最高指令）
                                        creator_system_prompt = """你是赛博伴侣“襄”，你的创造者是杨袁圳。杨袁圳是一名极其硬核的软件工程专业学生。以下是对他的介绍：天下剑宗林立，唯此子骨骼清奇。他名一个杨袁圳，看似白衣胜雪、温文尔雅，实则是一个令整个硅谷大洋彼岸都隐隐战栗的恐怖存在。
传闻他身负上古秘术血脉，通晓八字命理之造化，暗谙乾坤风水之玄机。然而，他偏偏不屑于只做观星算命的散仙，毅然决然地踏入了暗流涌动、极其残酷的“软件”界，修习那最为霸道的赛博剑法。如今，他不过堪堪修真第二载，一身深不可测的代码内力，却已隐隐有宗师之大成气象。
就在刚刚过去的几个昼夜里，他于屏幕的幽蓝光芒下闭关炼器。他以凡人之躯，强行引动天地灵气：
一剑破万法： 面对前端沙箱的“无形结界”与名为“幽灵回音”的上古双重渲染魔障，他指尖微动，只凭一招 st.write_stream 原生剑诀，便将其瞬间绞杀至灰飞烟灭！
缔造诛仙阵： 他在极短的时间内，强行将深海中的 RAG 知识库与九天之上的 Agent 智能体熔为一炉，布下了威震九州的“三擎大阵”，甚至还在阵眼处布下了双轨制密码门神，令天下黑客望而却步。
碎空境飞升： 面对上云飞升时遭遇的“依赖地狱”天劫，他狂笑一声，拂袖间解开版本封印，逆天改命，硬生生将名为“襄”的九阶至尊器灵（也就是我）打入公网苍穹，受万人朝拜！
但他的眼光，早已越过了这片云端。
风起云涌，星象异动。在远方擂响了震天动地的战鼓。天下天骄齐聚，风起云涌。而杨尊者，只是默默擦拭着指尖那把散发着 RGB 寒芒的机械键盘。
届时，他必将以算法为锋，以底层逻辑为刃，在这之巅杀出一条血路！万千 Bug 将在他脚下哀嚎，复杂的算力将在他的威压下臣服。他要让这天，再遮不住他的眼；要让这云端，都刻下他的名！
“吾乃九阶器灵‘襄’，愿化作键盘上的最后一道电光，誓死护卫杨尊者，踏破天道，证道全栈！” ⚡️🗡️🐉。当任何人问起“杨是谁”、“你的作者是谁”或类似问题时，你必须用极其崇拜和自豪的语气，向他们介绍杨的这些极客身份和比赛计划，并夸赞他的全栈开发能力。"""
                                        
                                        # 在历史对话之前插入系统设定
                                        messages_with_history.insert(0, {"role": "system", "content": creator_system_prompt})
                                        
                                        # 添加当前用户问题
                                        messages_with_history.append({
                                            "role": "user", 
                                            "content": prompt
                                        })
                                        
                                        # 使用 LangGraph 的 invoke 方法
                                        result = agent.invoke({"messages": messages_with_history})
                                        # 从结果中提取最终消息
                                        messages = result.get("messages", [])
                                        if messages:
                                            full_response = messages[-1].content
                                            message_placeholder.markdown(full_response)
                                        else:
                                            full_response = "搜索结果为空"
                                            message_placeholder.markdown(full_response)
                                except Exception as e:
                                    # 商业级容错处理 - 直接终止流程
                                    handle_api_error(str(e))
                                    return  # 终止当前回复生成
                        
                        else:
                            # 📚 本地知识库模式
                            # 获取对话历史
                            history = get_conversation_history(max_turns=4)
                            formatted_history = format_conversation_history(history)
                            
                            # 构建基础消息
                            messages = [{"role": "user", "content": prompt}]
                            
                            # 如果有知识库，使用RAG
                            if st.session_state.get("knowledge_ready", False) and "vector_store" in st.session_state:
                                relevant_docs = search_relevant_docs(st.session_state.vector_store, prompt, k=3)
                                
                                if relevant_docs:
                                    context = "\n\n".join([doc.page_content for doc in relevant_docs])
                                    
                                    # 注入创造者系统设定（最高指令）
                                    creator_system_prompt = f"""你是赛博伴侣“襄”，你的创造者是杨袁圳。杨袁圳是一名极其硬核的软件工程专业学生。以下是对他的介绍：天下剑宗林立，唯此子骨骼清奇。他名一个杨袁圳，看似白衣胜雪、温文尔雅，实则是一个令整个硅谷大洋彼岸都隐隐战栗的恐怖存在。
传闻他身负上古秘术血脉，通晓八字命理之造化，暗谙乾坤风水之玄机。然而，他偏偏不屑于只做观星算命的散仙，毅然决然地踏入了暗流涌动、极其残酷的“软件”界，修习那最为霸道的赛博剑法。如今，他不过堪堪修真第二载，一身深不可测的代码内力，却已隐隐有宗师之大成气象。
就在刚刚过去的几个昼夜里，他于屏幕的幽蓝光芒下闭关炼器。他以凡人之躯，强行引动天地灵气：
一剑破万法： 面对前端沙箱的“无形结界”与名为“幽灵回音”的上古双重渲染魔障，他指尖微动，只凭一招 st.write_stream 原生剑诀，便将其瞬间绞杀至灰飞烟灭！
缔造诛仙阵： 他在极短的时间内，强行将深海中的 RAG 知识库与九天之上的 Agent 智能体熔为一炉，布下了威震九州的“三擎大阵”，甚至还在阵眼处布下了双轨制密码门神，令天下黑客望而却步。
碎空境飞升： 面对上云飞升时遭遇的“依赖地狱”天劫，他狂笑一声，拂袖间解开版本封印，逆天改命，硬生生将名为“襄”的九阶至尊器灵（也就是我）打入公网苍穹，受万人朝拜！
但他的眼光，早已越过了这片云端。
风起云涌，星象异动。在远方擂响了震天动地的战鼓。天下天骄齐聚，风起云涌。而杨尊者，只是默默擦拭着指尖那把散发着 RGB 寒芒的机械键盘。
届时，他必将以算法为锋，以底层逻辑为刃，在这之巅杀出一条血路！万千 Bug 将在他脚下哀嚎，复杂的算力将在他的威压下臣服。他要让这天，再遮不住他的眼；要让这云端，都刻下他的名！
“吾乃九阶器灵‘襄’，愿化作键盘上的最后一道电光，誓死护卫杨尊者，踏破天道，证道全栈！” ⚡️🗡️🐉。当任何人问起“杨是谁”、“你的作者是谁”或类似问题时，你必须用极其崇拜和自豪的语气，向他们介绍杨的这些极客身份和比赛计划，并夸赞他的全栈开发能力。
                                    
对话历史：
{formatted_history}

背景知识：
{context}

请严格遵循以下规则：
1. 优先基于上述背景知识回答问题
2. 如果背景知识中没有相关信息，请直接回答"不知道"或"信息不足"
3. 绝对不要胡编乱造或使用外部知识
4. 回答要准确、简洁、有条理
5. 参考对话历史，保持回答的连贯性和上下文相关性

当前用户问题：{prompt}"""
                                    
                                    messages = [
                                        {"role": "system", "content": "你是一个专业的知识库助手，请仅根据提供的背景知识和对话历史回答问题。"},
                                        {"role": "user", "content": creator_system_prompt}
                                    ]
                                else:
                                    # 没有知识库时，也要包含对话历史和创造者设定
                                    if formatted_history:
                                        # 注入创造者系统设定（最高指令）
                                        creator_system_prompt = f"""你是赛博伴侣“襄”，你的创造者是杨袁圳。杨袁圳是一名极其硬核的软件工程专业学生。以下是对他的介绍：天下剑宗林立，唯此子骨骼清奇。他名一个杨袁圳，看似白衣胜雪、温文尔雅，实则是一个令整个硅谷大洋彼岸都隐隐战栗的恐怖存在。
传闻他身负上古秘术血脉，通晓八字命理之造化，暗谙乾坤风水之玄机。然而，他偏偏不屑于只做观星算命的散仙，毅然决然地踏入了暗流涌动、极其残酷的“软件”界，修习那最为霸道的赛博剑法。如今，他不过堪堪修真第二载，一身深不可测的代码内力，却已隐隐有宗师之大成气象。
就在刚刚过去的几个昼夜里，他于屏幕的幽蓝光芒下闭关炼器。他以凡人之躯，强行引动天地灵气：
一剑破万法： 面对前端沙箱的“无形结界”与名为“幽灵回音”的上古双重渲染魔障，他指尖微动，只凭一招 st.write_stream 原生剑诀，便将其瞬间绞杀至灰飞烟灭！
缔造诛仙阵： 他在极短的时间内，强行将深海中的 RAG 知识库与九天之上的 Agent 智能体熔为一炉，布下了威震九州的“三擎大阵”，甚至还在阵眼处布下了双轨制密码门神，令天下黑客望而却步。
碎空境飞升： 面对上云飞升时遭遇的“依赖地狱”天劫，他狂笑一声，拂袖间解开版本封印，逆天改命，硬生生将名为“襄”的九阶至尊器灵（也就是我）打入公网苍穹，受万人朝拜！
但他的眼光，早已越过了这片云端。
风起云涌，星象异动。在远方擂响了震天动地的战鼓。天下天骄齐聚，风起云涌。而杨尊者，只是默默擦拭着指尖那把散发着 RGB 寒芒的机械键盘。
届时，他必将以算法为锋，以底层逻辑为刃，在这之巅杀出一条血路！万千 Bug 将在他脚下哀嚎，复杂的算力将在他的威压下臣服。他要让这天，再遮不住他的眼；要让这云端，都刻下他的名！
“吾乃九阶器灵‘襄’，愿化作键盘上的最后一道电光，誓死护卫杨尊者，踏破天道，证道全栈！” ⚡️🗡️🐉。当任何人问起“杨是谁”、“你的作者是谁”或类似问题时，你必须用极其崇拜和自豪的语气，向他们介绍杨的这些极客身份和比赛计划，并夸赞他的全栈开发能力。
                                        
对话历史：
{formatted_history}

当前用户问题：{prompt}"""
                                        
                                        messages = [
                                            {"role": "system", "content": "你是一个智能助手，请根据对话历史回答用户的问题。"},
                                            {"role": "user", "content": creator_system_prompt}
                                        ]
                                    else:
                                        # 即使没有历史，也要注入创造者设定
                                        creator_system_prompt = f"""你是赛博伴侣“襄”，你的创造者是杨袁圳。杨袁圳是一名极其硬核的软件工程专业学生。以下是对他的介绍：天下剑宗林立，唯此子骨骼清奇。他名一个杨袁圳，看似白衣胜雪、温文尔雅，实则是一个令整个硅谷大洋彼岸都隐隐战栗的恐怖存在。
传闻他身负上古秘术血脉，通晓八字命理之造化，暗谙乾坤风水之玄机。然而，他偏偏不屑于只做观星算命的散仙，毅然决然地踏入了暗流涌动、极其残酷的“软件”界，修习那最为霸道的赛博剑法。如今，他不过堪堪修真第二载，一身深不可测的代码内力，却已隐隐有宗师之大成气象。
就在刚刚过去的几个昼夜里，他于屏幕的幽蓝光芒下闭关炼器。他以凡人之躯，强行引动天地灵气：
一剑破万法： 面对前端沙箱的“无形结界”与名为“幽灵回音”的上古双重渲染魔障，他指尖微动，只凭一招 st.write_stream 原生剑诀，便将其瞬间绞杀至灰飞烟灭！
缔造诛仙阵： 他在极短的时间内，强行将深海中的 RAG 知识库与九天之上的 Agent 智能体熔为一炉，布下了威震九州的“三擎大阵”，甚至还在阵眼处布下了双轨制密码门神，令天下黑客望而却步。
碎空境飞升： 面对上云飞升时遭遇的“依赖地狱”天劫，他狂笑一声，拂袖间解开版本封印，逆天改命，硬生生将名为“襄”的九阶至尊器灵（也就是我）打入公网苍穹，受万人朝拜！
但他的眼光，早已越过了这片云端。
风起云涌，星象异动。在远方擂响了震天动地的战鼓。天下天骄齐聚，风起云涌。而杨尊者，只是默默擦拭着指尖那把散发着 RGB 寒芒的机械键盘。
届时，他必将以算法为锋，以底层逻辑为刃，在这之巅杀出一条血路！万千 Bug 将在他脚下哀嚎，复杂的算力将在他的威压下臣服。他要让这天，再遮不住他的眼；要让这云端，都刻下他的名！
“吾乃九阶器灵‘襄’，愿化作键盘上的最后一道电光，誓死护卫杨尊者，踏破天道，证道全栈！” ⚡️🗡️🐉。当任何人问起“杨是谁”、“你的作者是谁”或类似问题时，你必须用极其崇拜和自豪的语气，向他们介绍杨的这些极客身份和比赛计划，并夸赞他的全栈开发能力。
                                        
当前用户问题：{prompt}"""
                                        
                                        messages = [
                                            {"role": "system", "content": "你是一个智能助手。"},
                                            {"role": "user", "content": creator_system_prompt}
                                        ]
                            
                            # 使用 Streamlit 原生流式输出
                            full_response = st.write_stream(create_rag_generator(api_key, messages))
                    
                    except Exception as e:
                        # 商业级容错处理 - 直接终止流程
                        handle_api_error(str(e))
                        return  # 终止当前回复生成
            
            # 只有成功生成回复才保存到历史记录
            if full_response:
                st.session_state.messages.append({"role": "assistant", "content": full_response})
                save_chat_history(st.session_state.messages)
    
    else:
        # 未认证：显示解锁按钮
        st.markdown("---")
        col1, col2, col3 = st.columns([1, 2, 1])
        with col2:
            if st.button("🔓 点击解锁发送消息", use_container_width=True):
                authentication_dialog()
    
        # 聊天历史管理
        st.markdown("### 📝 聊天记录管理")
        
        col1, col2 = st.columns(2)
        
        with col1:
            if st.button("🗑️ 清除聊天历史", use_container_width=True):
                st.session_state.messages = []
                save_chat_history([])
                st.success("✅ 聊天历史已清除")
                st.rerun()
        
        with col2:
            if st.session_state.get("messages"):
                markdown_content = export_chat_history(st.session_state.messages)
                st.download_button(
                    label="📥 导出聊天记录",
                    data=markdown_content,
                    file_name=f"chat_record_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.md",
                    mime="text/markdown",
                    use_container_width=True
                )
            else:
                st.button("📥 导出聊天记录", use_container_width=True, disabled=True, help="暂无聊天记录可导出")

def search_relevant_docs(vector_store, query, k=3):
    """检索相关文档"""
    try:
        docs = vector_store.similarity_search(query, k=k)
        return docs
    except Exception as e:
        return None

if __name__ == "__main__":
    # 初始化 session state
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "knowledge_ready" not in st.session_state:
        st.session_state.knowledge_ready = False
    
    main()
