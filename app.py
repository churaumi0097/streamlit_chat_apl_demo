# -*- coding: utf-8 -*-
import sqlite3
import streamlit as st
from streamlit_chat import message 
from st_on_hover_tabs import on_hover_tabs 
from datetime import datetime
import uuid

# --- データベース設定 ---
DB_NAME = 'chat_history.db' # データベースファイル名

# --- データベース操作関数群 ---

# 1. データベース初期化：テーブルが存在しなければ作成 (session_id列を含む)
def init_db():
    """DBファイルに接続し、新しいスキーマでmessagesテーブルを作成する。"""
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY,
            session_id TEXT,  -- セッションID列
            is_user INTEGER,  -- 1: ユーザー, 0: ボット
            content TEXT
        )
    ''')
    conn.commit()
    conn.close()

# 2. メッセージ保存
def save_message(session_id, is_user, content):
    """メッセージをDBに保存する。"""
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("INSERT INTO messages (session_id, is_user, content) VALUES (?, ?, ?)", 
              (session_id, is_user, content))
    conn.commit()
    conn.close()

# 3. 履歴読み込み（特定のセッションIDのメッセージのみ）
def load_history(session_id):
    """特定のセッションIDに紐づく履歴を取得し、st.session_stateに反映させる。"""
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT is_user, content FROM messages WHERE session_id = ? ORDER BY id", (session_id,))
    rows = c.fetchall()
    conn.close()
    
    # セッションステートをクリアし、DB履歴で再構築
    st.session_state['past'] = []
    st.session_state['generated'] = []
    
    for is_user, content in rows:
        if is_user == 1:
            st.session_state['past'].append(content)
        else:
            st.session_state['generated'].append(content)

# 4. 全セッションIDの取得
def get_all_session_ids():
    """保存されている全てのセッションIDをユニークなリストとして取得する。"""
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    # 最新のセッションがリストの先頭に来るように降順で取得
    c.execute("SELECT DISTINCT session_id FROM messages ORDER BY session_id DESC")
    sessions = [row[0] for row in c.fetchall()]
    conn.close()
    return sessions

# 5. 特定のセッションを削除
def delete_session(session_id):
    """特定のセッションIDに紐づく全てのメッセージを削除する。"""
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("DELETE FROM messages WHERE session_id = ?", (session_id,))
    conn.commit()
    conn.close()

# 6. 全履歴を完全にクリア
def clear_all_history():
    """DBの全履歴（全てのセッション）を削除する。"""
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("DELETE FROM messages")
    conn.commit()
    conn.close()

# --- コールバック関数の定義 ---

# ユーザー入力時の処理
def on_input_change():
    """ユーザー入力時に呼ばれ、メッセージを処理・保存する。"""
    user_input = st.session_state.user_input
    session_id = st.session_state.current_session_id
    
    if user_input:
        # ユーザーメッセージをDBとセッションに保存
        save_message(session_id, is_user=1, content=user_input)
        st.session_state.past.append(user_input)

        # ボットの応答を生成（オウム返し）
        bot_response = f"「{user_input}」ですね。了解しました！"
        
        # ボットの応答をDBとセッションに保存
        save_message(session_id, is_user=0, content=bot_response)
        st.session_state.generated.append(bot_response)
        
        st.session_state.user_input = "" 

# New Chat ボタンの機能
def start_new_chat():
    """新しいセッションIDを生成し、チャットを初期化する。"""
    # 新しいセッションIDを生成 (一意性と順序性のために日付とUUIDを組み合わせ)
    new_id = datetime.now().strftime("%Y%m%d%H%M%S") + "_" + str(uuid.uuid4())[:4]
    st.session_state.current_session_id = new_id
    
    # セッションステートを初期化（表示上のクリア）
    st.session_state['past'] = [] 
    st.session_state['generated'] = []
    
    # 初期メッセージを新しいセッションIDで保存し、表示
    initial_bot_msg = "新しいチャットセッションを開始しました。"
    initial_user_msg = "よろしく！"
    
    st.session_state['generated'] = [initial_bot_msg]
    st.session_state['past'] = [initial_user_msg]
    
    save_message(new_id, is_user=0, content=initial_bot_msg)
    save_message(new_id, is_user=1, content=initial_user_msg)
    
    # セッションリストを更新するために再実行を要求
    st.rerun()

# 過去のセッションを選択したときの処理
def switch_session():
    """サイドバーで選択されたセッションに切り替える。"""
    selected_display_name = st.session_state.session_selector # st.selectboxのキーの値
    
    # 表示名から実際のセッションIDを取得
    session_map = st.session_state.session_map 
    selected_id = session_map.get(selected_display_name)
    
    if selected_id:
        st.session_state.current_session_id = selected_id
        load_history(selected_id)
    

# ----------------------------------------------------------------------
# --- アプリケーション起動時の初期処理 ---
# ----------------------------------------------------------------------

# 1. データベースの初期化 (テーブルが存在しない場合のみ作成)
init_db() 

# 2. セッションIDの初期設定
if 'current_session_id' not in st.session_state:
    all_sessions = get_all_session_ids()
    if all_sessions:
        # 既存のセッションがあれば最新のものをロード
        st.session_state.current_session_id = all_sessions[0]
    else:
        # 初回起動時、またはDBが空の場合に新しいセッションを作成
        # start_new_chat()はst.experimental_rerun()を含むため、ここでは直接呼び出さない
        # 初期セッションIDを生成する
        new_id = datetime.now().strftime("%Y%m%d%H%M%S") + "_" + str(uuid.uuid4())[:4]
        st.session_state.current_session_id = new_id
        
        # 初期メッセージを保存
        initial_bot_msg = "ようこそ！新しいセッションを作成しました。"
        initial_user_msg = "スタート！"
        save_message(new_id, is_user=0, content=initial_bot_msg)
        save_message(new_id, is_user=1, content=initial_user_msg)


# 3. 履歴のロード (現在のセッションIDに基づいて)
load_history(st.session_state.current_session_id)


# ----------------------------------------------------------------------
# --- Streamlit UI設定 ---
# ----------------------------------------------------------------------

st.set_page_config(page_title="セッション管理チャットボット", layout="wide")
st.title("📂 会話セッション管理付きチャットアプリ")

# CSSの読み込み (style.cssが必須)
try:
    with open('style.css', encoding='utf-8') as f:
        st.markdown(f'<style>{f.read()}</style>', unsafe_allow_html=True)
except FileNotFoundError:
    st.error("⚠️ 'style.css' ファイルが見つかりません。Streamlit-on-Hover-tabsの動作にはこのファイルが必要です。")


# --- サイドバー (on_hover_tabsによるナビゲーション) ---
with st.sidebar:
    
    selected_tab = on_hover_tabs(
        tabName=['チャット', '履歴管理'],
        iconName=['chat_bubble', 'history'], 
        default_choice=0
    )


# ----------------------------------------------------------------------
# --- メインコンテンツの切り替え ---
# ----------------------------------------------------------------------

if selected_tab == 'チャット':
    # 💬 チャット UI
    st.header(f"💬 現在のセッション: {st.session_state.current_session_id[:15]}...")
    
    # ★★★ New Chat ボタンの分離 ★★★
    st.button("✨新しいチャットを開始", on_click=start_new_chat)
    st.markdown("---")
    
    response_container = st.container()
    
    with response_container:
        if st.session_state['generated']:
            # st-chatを使用して履歴を全て表示
            for i in range(len(st.session_state['generated'])):
                # keyにsession_idを含めることで、セッション切り替え時にキーの衝突を防ぐ
                message(st.session_state['past'][i], is_user=True, key=f"{i}_user_{st.session_state.current_session_id}")
                message(st.session_state['generated'][i], key=f"{i}_bot_{st.session_state.current_session_id}")
    
    # ユーザー入力欄
    input_container = st.container()
    
    with input_container:
        st.text_input(
            "メッセージを入力してください:", 
            on_change=on_input_change, 
            key="user_input"
        )
        
elif selected_tab == '履歴管理':
    # 📚 履歴管理 UI
    st.header("📚 過去の会話セッション管理")
    st.write("保存されているセッションの切り替えや、個別の履歴削除を行います。")
    st.markdown("---")
    
    all_sessions = get_all_session_ids()
    
    if all_sessions:
        # セッションIDを日付/時刻形式に変換して表示
        display_options = []
        session_map = {}
        for session_id in all_sessions:
            try:
                # 'YYYYMMDDHHMMSS_UUID' 形式から日付部分を抽出
                timestamp_part = session_id.split('_')[0]
                dt_object = datetime.strptime(timestamp_part, "%Y%m%d%H%M%S")
                display_name = dt_object.strftime("%Y/%m/%d %H:%M:%S") + f" (ID: {session_id[-4:]})"
                
                display_options.append(display_name)
                session_map[display_name] = session_id
            except:
                display_options.append(f"不明なセッション (ID: {session_id[-4:]})")
                session_map[f"不明なセッション (ID: {session_id[-4:]})"] = session_id

        # 現在のセッションIDに対応する表示名を特定
        current_display_name = next((name for name, id in session_map.items() if id == st.session_state.current_session_id), display_options[0])
        
        # 履歴選択ドロップダウン
        selected_display_name = st.selectbox(
            "過去のセッションを選択して切り替える:",
            options=display_options,
            index=display_options.index(current_display_name),
            key="session_selector",
            on_change=switch_session # 選択したらセッション切り替えを実行
        )
        # セッションIDと表示名のマッピングをセッションステートに保存
        st.session_state.session_map = session_map

        st.success(f"現在チャットタブで表示中のセッションID: **{st.session_state.current_session_id}**")

        st.markdown("### 選択したセッションの削除")
        
        # 削除ボタン
        if st.button(f"🗑️ 選択中のセッションをデータベースから削除"):
            session_to_delete = st.session_state.current_session_id
            delete_session(session_to_delete)
            st.warning(f"セッションID {session_to_delete[:8]}... を削除しました。")
            
            # 削除後、新しいセッションを開始して再実行
            start_new_chat() 
            
        st.markdown("---")
        
        # ★★★ 全履歴クリア ボタンの分離 ★★★
        st.markdown("### 全履歴の完全クリア")
        if st.button("🚨 DBの**全ての**履歴を完全にクリア", type="primary"):
            clear_all_history()
            st.error("データベース内の全ての会話履歴を削除しました。")
            start_new_chat()
            
        st.info("このボタンは、全てのセッションをデータベースファイルから完全に削除し、空のDBで新しいチャットを開始します。")