import telebot
from telebot import types
import sqlite3
import numpy as np
import pandas as pd
from sentence_transformers import SentenceTransformer, util
import random

bot = telebot.TeleBot('6546479228:AAF8JD8hg5-ChRImPqkJ5tKdOj3wi9E1YHQ')
model = SentenceTransformer('all-MiniLM-L6-v2')

# Счетаем все средние значения близости предложений у пользователя с другими
# Перед подсчетом правильно считываем данные, заменяя ненужные символы
def calculate_pairs_scores_1(data, user_id, alias_num):
    pair_id_list = []
    scores_by_i = []
    scores_list = []
    user_names_list = []
    contacts_list = []
    strings_count, _ = data.shape
    user_indx = data.index[data['user_id'] == user_id].tolist()[0]
    for i in range(len(data['embedding_1'])):
        try:
            for j in range(1, alias_num + 1):
                data[f'embedding_{j}'][i] = np.array(data[f'embedding_{j}'][i].replace('[', ' ').replace(']', ' ').split()).astype(np.float64)
        except:
            pass
    for i in range(0,strings_count):
        cosine_scores = []
        inner_scores = []
        try:
            for k in range(1, alias_num + 1):
                # Меняем местами Ответ про другого и про себя.
                if k == 4:
                    if i == user_indx:
                        cosine_score = float(util.cos_sim(np.array(data.iloc[user_indx][f'embedding_{4}'], dtype='float'), np.array(data.iloc[i][f'embedding_{4}'], dtype='float')))
                    else:
                        cosine_score = float(util.cos_sim(np.array(data.iloc[user_indx][f'embedding_{4}'], dtype='float'), np.array(data.iloc[i][f'embedding_{5}'], dtype='float')))
                elif k == 5:
                    if i == user_indx:
                        cosine_score = float(util.cos_sim(np.array(data.iloc[user_indx][f'embedding_{5}'], dtype='float'), np.array(data.iloc[i][f'embedding_{5}'], dtype='float')))
                    else:
                        cosine_score = float(util.cos_sim(np.array(data.iloc[user_indx][f'embedding_{5}'], dtype='float'), np.array(data.iloc[i][f'embedding_{4}'], dtype='float')))
                else:
                    cosine_score = float(util.cos_sim(np.array(data.iloc[user_indx][f'embedding_{k}'], dtype='float'), np.array(data.iloc[i][f'embedding_{k}'], dtype='float')))
                cosine_scores.append(cosine_score)
            #cosine_scores.sort(reverse=True)
            #if np.mean(cosine_scores[0:mean_scor_num]) > 0.9:
            #    scores_to_list = np.mean(cosine_scores)
            #else:
            #    scores_to_list = np.mean(cosine_scores[0:mean_scor_num])
            scores_to_list = np.mean(cosine_scores)
        except:
            scores_to_list = 0
        scores_list.append(np.mean(scores_to_list))
        pair_id_list.append(data.iloc[i][f'user_id'])
    scores_by_i = np.array(scores_by_i)
    return scores_list, pair_id_list


def results_func(message, user_id, alias_num):
    connection = sqlite3.connect(db_name)
    cursor = connection.cursor()
    user_data = pd.read_sql(f"SELECT * FROM alias_users WHERE user_id = {user_id}", connection)
    user_gender = user_data.loc[0, 'user_gender']
    if user_gender == 0:
        search_gender = 1
    if user_gender == 1:
        search_gender = 0
    try:
        data_by_gender = pd.read_sql(f"SELECT * FROM alias_users WHERE user_gender = {search_gender}", connection)
        data = pd.concat([user_data,data_by_gender], ignore_index=True)
    except:
        data = user_data
    gif = open("hangover_gif.mp4", 'rb')
    bot.send_animation(message.chat.id, gif)
    bot.send_message(message.chat.id, 'Замечательно, ваши ответы обработаны, теперь поищем ваших единомышленников, рассчет и поиск может занять несколько минут💬⏳ так что не скучайте пока:)')
    #Очень важно помнить что мы передаем в calculate_pairs_scores_1 data с выбранным полом, и дальше используем тоже такую data
    scores_list, pair_id_list = calculate_pairs_scores_1(data, user_id, alias_num)
    #Записываем парные очки и списки id парных игроков.
    cursor.execute(f"UPDATE alias_users SET pair_similarity = '{scores_list}', pair_id_list = '{pair_id_list}' WHERE user_id = {user_id}")
    #data = pd.read_sql("SELECT * FROM alias_users", connection)
    names_list = data[data.user_id.isin(pair_id_list)]['user_name']
    contacts_list = data[data.user_id.isin(pair_id_list)]['contact']
    names_list = np.array(names_list)
    connection.commit()
    cursor.close()
    connection.close()

    result_table = np.array([pair_id_list,names_list,contacts_list,scores_list])
    result_table = result_table.T
    result_table = result_table[result_table[:,3].argsort()[::-1]]
    sorted_id, sorted_names, sorted_contacts, sorted_scores, = result_table.T
    info = ''

    global max_pairs_show
    if sorted_id.shape[0] < max_pairs_show:
        pairs_show = sorted_id.shape[0]
    else:
        pairs_show = max_pairs_show
    for i in range(0,pairs_show):
        if i == 0:
            info += '<b>Сходство ✨ Имя 🍀 Контакт ✏ №</b>\n'
            info += '------------------------------------------------------------\n'
        info += f'{round(sorted_scores[i],3)} ✨ {sorted_names[i]} 🍀 {sorted_contacts[i]} ✏ {i} \n'
    bot.send_sticker(message.chat.id, random.choice(results_stickers))
    bot.send_message(user_id, info, parse_mode="html")
    bot.send_message(user_id, 'Если хотите посмотреть ответы похожих игроков напишите его номер <b>№</b>', parse_mode="html")
    bot.send_message(user_id, 'Если хотите ответить на вопросы снова напишите <b>play</b>, чтобы просто обновить результаты <b>show</b>', parse_mode="html")
    bot.send_message(user_id, '(p.s. это тестовая версия и если какие то собщения дублируются или есть другие ошибки, пожалуйста попробуйте сыграть еще через 24 часа😌)', parse_mode="html")
    bot.register_next_step_handler(message, show_words_or_play_func)


hello_stickers = ['CAACAgIAAxkBAAEB5FtlTVjh7Ls5lV2HVhOg6lvUJDipAANKAANZu_wlnfLJgew3IWAzBA', 'CAACAgIAAxkBAAECFUplXSV6KF3F8dkX0TWTIjW1YHykggACbgUAAj-VzAqGOtldiLy3NTME',
                  'CAACAgEAAxkBAAECFUxlXSWGwX8nqJWxjt0NHjBZyyBqGwACzAIAAihq2UccTK0MiwaqTDME', 'CAACAgIAAxkBAAECFU5lXSWSVX39yUCszz6vngnfdmgrCQACIAADwZxgDGWWbaHi0krRMwQ',
                  'CAACAgIAAxkBAAECFVJlXSYFK8ZxqBNr6ZO0J279kBYIPgACXAkAAhhC7gh5RWRhM3yStDME']

contact_stickers = ['CAACAgIAAxkBAAEB5F9lTVrUuA3y2vy4Qc3fYTvS36aLYAACRgADWbv8JRLr_Wbcq939MwQ', 'CAACAgIAAxkBAAECGAVlXekTjJPiZZMmx_JCbOzEcbew7gACmgAD9wLID9HVBvL9etQ4MwQ',
                    'CAACAgIAAxkBAAECGA9lXenLZyeKn3uQiKnDIl8gA0DTlwACWgUAAj-VzAobFrmFvSDDnTME', 'CAACAgIAAxkBAAECGBNlXeoSbjoozYkBQePFzmdjR90PmQACNAADr8ZRGr2WC4V16TqzMwQ',
                    'CAACAgIAAxkBAAECGCJlXeyj7QNVavZ2EEV5cjZ7KUoNxwACLAADwZxgDLDdeXbj2CCVMwQ']

answer_stickers_1 = ['CAACAgIAAxkBAAECF8llXeGJwAEJqIE_eHWIz5WfroHtSwACKAADwZxgDKEyH9MLlol4MwQ', 'CAACAgIAAxkBAAECF6ZlXd9enmzAxQSVsk_O0UQNGG2hIgACUQADr8ZRGvLAcjetPyfvMwQ',
                    'CAACAgIAAxkBAAECF6xlXd-r22Vaboxff1P-BAy3Ibc6kgACRgADUomRI_j-5eQK1QodMwQ', 'CAACAgIAAxkBAAECF8NlXeC6PFeFx4txmWE-ieSnE9Vf5wACVQADr8ZRGmTn_PAl6RC_MwQ',
                    'CAACAgIAAxkBAAECF8VlXeEX-_q6H51SCAarnqQSOLzu9gACMgADwZxgDAcg_GnkzLPFMwQ']

answer_stickers_2 = ['CAACAgIAAxkBAAECF_FlXeTALE37gAMv30VHDsioo52GvgACRQADWbv8JfvUpDThE_jrMwQ',
                    'CAACAgIAAxkBAAECF-FlXePkjXaDUw2bhI9_cr07Tv7ggAACfgEAAiteUwuKssNGXp_J8TME', 'CAACAgIAAxkBAAECF-VlXeQX30Ti2XsAAS4_-wyIgeR9ZsYAAokBAAIrXlMLfNdkxurC8PQzBA',
                    'CAACAgEAAxkBAAECF_NlXeVQiirOK9SG-gweJTMh8UDQkwAClwIAAv1R6UY4ItyFZEJuyTME', 'CAACAgIAAxkBAAECF_llXeX87JyrzeHxb5xfJT9JwRHyVAACPwADWbv8JWJkzQGnooiqMwQ']

results_stickers = ['CAACAgEAAxkBAAECFWxlXSw4kqyGX-NmgbKsD5yf3nhVoQACSgEAAqAEKUeGW2eKQ_fKMTME', 'CAACAgIAAxkBAAECFW5lXSxES69d6MNrfpfaAAG6ubKnTDwAAqAAA_cCyA_DRx0BoJvAGjME',
                    'CAACAgIAAxkBAAECFXRlXSxei9_ybdvDxS5rk-HA-NVA7gACZgADWbv8JZy8mJK_t4cXMwQ', 'CAACAgIAAxkBAAECFXhlXSyJEp0dC4jaJTteAAHMwX6h9dEAAikAA8GcYAzwS6kev9jffDME']

db_name = 'dates_soulmates.db'
alias_num = 10
word_1 = '<b>Какие жизненные ценности для вас наиболее важны?</b>'
word_2 = '<b>Как вы любите отдыхать?</b>'
word_3 = '<b>Опишите немного ваши мечты.</b>'
word_4 = '<b>Как бы вы описали своего идеального партнера 3мя словами?</b>'
word_5 = '<b>Какими 3мя словами вы бы описали себя?</b>'
word_6 = '<b>А как вы думаете, что самое важное для хороших отношений?</b>' 
word_7 = '<b>А что по вашему мнению, наоборот, самое губительное для отношений?</b>'
word_8 = '<b>Что для вас значит любовь и любить?</b>'
word_9 = '<b>Какой вы хотите видеть свою жизнь через 5 лет?</b>' 
word_10 = '<b>И последний вопрос, напишите пожалуйста что такое для вас "Свобода"?</b>'
words = [word_1, word_2, word_3, word_4, word_5, word_6, word_7, word_8, word_9, word_10]

alias_answer_1 = None
alias_answer_1  = None
alias_answer_3 = None
alias_answer_4 = None
alias_answer_5 = None
alias_answer_6 = None
alias_answer_7 = None
alias_answer_8 = None
alias_answer_9 = None
alias_answer_10 = None
min_length = 0
mean_scor_num = 5
max_pairs_show = 30

connection = sqlite3.connect(db_name)
cursor = connection.cursor()
cursor.execute('CREATE TABLE IF NOT EXISTS alias_users (user_id int, user_name varchar(50), user_gender int, contact TEXT, alias_answer_1 TEXT, \
               alias_answer_2 TEXT, alias_answer_3 TEXT, alias_answer_4 TEXT, alias_answer_5 TEXT, alias_answer_6 TEXT, alias_answer_7 TEXT, \
               alias_answer_8 TEXT, alias_answer_9 TEXT, alias_answer_10 TEXT, \
               embedding_1 BLOB, embedding_2 BLOB, embedding_3 BLOB,  embedding_4 BLOB, embedding_5 BLOB, embedding_6 BLOB, embedding_7 BLOB, \
               embedding_8 BLOB, embedding_9 BLOB, embedding_10 BLOB, \
               pair_similarity BLOB, pair_id_list BLOB)')
connection.commit()
cursor.close()
connection.close()


@bot.message_handler(commands=['start'])
def main(message):
    bot.send_sticker(message.chat.id, random.choice(hello_stickers))
    bot.send_message(message.chat.id, 'Здравствуйте дорогие друзья)👋 \nДобро пожаловать в \n<b>Dates Soulmates AI</b> или \n<b>Родственные Души ИИ</b>✨ \n\nНадеемся тебе понравится✌', parse_mode="html")
    bot.send_message(message.chat.id, ''' Залог успешных отношений во многом это общие взгляды, поэтому интересно было бы найти кого то кто мыслит подобно вам.🙃💫
        \nСыграйте в небольшой квест, ответьте на 10 вопросов и на основании ваших ответов, и применения к ним глубокой нейронной сети класса родственного к GPT, мы сможем найти замечательные пары с близкими к вам взглядам.
        \nНу что же давайте сыграем:)🎡''')
    bot.send_message(message.chat.id,'Чтобы ответить на вопросы нажмите "<b>play</b>" \n Если вы хотите посмотреть близких людей (вдруг есть изменения) то напишите "<b>show</b>" ', parse_mode="html" )
    bot.register_next_step_handler(message, play_or_show_func)

@bot.message_handler()
def play_or_show_func(message):
    user_id = message.chat.id
    global alias_num
    try:
        choice = message.text.strip().lower()
        if choice == 'play':
            connection = sqlite3.connect(db_name)
            cursor = connection.cursor()
            cursor.execute(f"SELECT * FROM alias_users WHERE user_id = {user_id};" )
            user = cursor.fetchall()
            if len(user) != 0:
                bot.send_message(message.chat.id,'Так как вы уже играли если хотите пропустить какой то вопрос или заполнение имени и контакта просто напишите <b>-</b>', parse_mode="html")
            cursor.close()
            connection.close()
            bot.send_message(message.chat.id,'Для начала напиши свое <b>имя</b>, чтобы его смогли увидеть похожие игроки ✏️', parse_mode="html")
            bot.register_next_step_handler(message, save_name_func)
        elif choice == 'show':
            try:
                results_func(message, user_id, alias_num)
            except:
                bot.send_message(message.chat.id,'Похоже вы еще не играли и ваших данных нет, пожалуйста сыграйте)😊')
                bot.send_message(message.chat.id,'Для начала напиши свое имя, чтобы его смогли увидеть похожие игроки ✏️')
                bot.register_next_step_handler(message, save_name_func)
        else:
            bot.send_message(message.chat.id,'Я вас не понял, напишите пожалуйста еще раз <b>play</b> или <b>show</b> 😊', parse_mode="html")
            bot.register_next_step_handler(message, play_or_show_func)
    except:
        bot.send_message(message.chat.id,'Я вас не понял, напишите пожалуйста еще раз <b>play</b> или <b>show</b> 😊', parse_mode="html")
        bot.register_next_step_handler(message, play_or_show_func)


@bot.message_handler()
def save_name_func(message):
    try:
        mess = message.text.strip()
        connection = sqlite3.connect(db_name)
        cursor = connection.cursor()
        if message.text.strip() == '-':
            cursor.execute(f"SELECT * FROM alias_users WHERE user_id = {message.chat.id};" )
            user = cursor.fetchall()
            if len(user) == 0:
                bot.send_message(message.chat.id,'Похоже вы еще не играли и ваших данных нет, пожалуйста напишите ваше имя😊')
                bot.register_next_step_handler(message, save_name_func)
            else:
                bot.send_message(message.chat.id,'Напишите пожалуйста кто вы, напишите слово <b>девушка</b> или <b>мужчина</b>😊', parse_mode="html")
                bot.register_next_step_handler(message, save_gender_func)
        else:
            user_name = message.text.strip()
            if len(user_name) > 50:
                bot.send_message(message.chat.id,'Пожалуйста придумайте имя немного покороче😌')
                bot.register_next_step_handler(message, save_name_func)
            else:
                cursor.execute(f"SELECT * FROM alias_users WHERE user_id = {message.chat.id};" )
                user = cursor.fetchall()
                if len(user) == 0:
                    cursor.execute(f"INSERT INTO alias_users (user_id, user_name) VALUES ('{message.chat.id}', '{user_name}')")
                else:
                    cursor.execute(f"UPDATE alias_users SET user_name = '{user_name}' WHERE user_id = {message.chat.id}")
                bot.send_message(message.chat.id,'Напишите пожалуйста кто вы, напишите слово "<b>девушка</b>" или "<b>мужчина</b>"😊', parse_mode="html")
                bot.register_next_step_handler(message, save_gender_func)
        connection.commit()
        cursor.close()
        connection.close()
    except:
        bot.send_message(message.chat.id,'Немного непонятно, напишите пожалуйста именно какой нибудь <b>текст</b>😊', parse_mode="html")
        bot.register_next_step_handler(message, save_name_func)


@bot.message_handler()
def save_gender_func(message):
    try:
        mess = message.text.strip()
        connection = sqlite3.connect(db_name)
        cursor = connection.cursor()
        if message.text.strip() == '-':
            cursor.execute(f"SELECT user_gender FROM alias_users WHERE user_id = {message.chat.id}" )
            user_gender = cursor.fetchall()
            if user_gender[0][0] == None:
                bot.send_message(message.chat.id,'Похоже вы еще не играли и ваших данных нет, пожалуйста напишите <b>девушка</b> вы или <b>мужчина</b>😊', parse_mode="html")
                bot.register_next_step_handler(message, save_gender_func)
            else:
                bot.send_message(message.chat.id,'Напиши свой ник в telegram или номер телефона или удобный способ связи, чтобы другие заинтересовавшиеся игрки смогли написать тебе🤙')
                bot.register_next_step_handler(message, contact_func)
        else:
            gender = message.text.strip().lower()
            if gender == 'девушка':
                user_gender = 0
                #try:
                cursor.execute(f"UPDATE alias_users SET user_gender = '{user_gender}' WHERE user_id = {message.chat.id}")
                #except:
                #    cursor.execute(f"INSERT INTO alias_users (user_gender) VALUES ('{user_gender}')")
                bot.register_next_step_handler(message, contact_func)
                bot.send_message(message.chat.id,'Напиши свой ник в telegram или номер телефона или удобный способ связи, чтобы другие заинтересовавшиеся игрки смогли написать тебе🤙')
            elif gender == 'мужчина':
                user_gender = 1
                #try:
                cursor.execute(f"UPDATE alias_users SET user_gender = '{user_gender}' WHERE user_id = {message.chat.id}")
                #except:
                #    cursor.execute(f"INSERT INTO alias_users (user_gender) VALUES ('{user_gender}')")
                bot.register_next_step_handler(message, contact_func)
                bot.send_message(message.chat.id,'Напиши свой ник в telegram или номер телефона или удобный способ связи, чтобы подходящие пары смогли написать тебе🤙')
            else:
                bot.send_message(message.chat.id,'Я вас не понял, пожалуйста напишите <b>девушка</b> вы или <b>мужчина</b>😊', parse_mode="html")
                bot.register_next_step_handler(message, save_gender_func)
        connection.commit()
        cursor.close()
        connection.close()
    except:
        bot.send_message(message.chat.id,'Немного непонятно, напишите пожалуйста именно какой нибудь <b>текст</b> 😊', parse_mode="html")
        bot.register_next_step_handler(message, save_gender_func)

@bot.message_handler()
def contact_func(message):
    try:
        mess = message.text.strip()
        connection = sqlite3.connect(db_name)
        cursor = connection.cursor()
        if message.text.strip() == '-':
            cursor.execute(f"SELECT contact FROM alias_users WHERE user_id = {message.chat.id}" )
            contact = cursor.fetchall()
            if contact[0][0] == None:
                bot.send_message(message.chat.id,'Похоже вы еще не играли и ваших данных нет, пожалуйста напишите контакт с вами😊')
                bot.register_next_step_handler(message, contact_func) 
            else:
                bot.send_sticker(message.chat.id, random.choice(contact_stickers))
                bot.send_message(message.chat.id,'Замечательно, теперь вам предстоит ответить на несколько вопросов, которые помогут найти наиболее близких вам людей, желаем приятной игры🤗')
                bot.send_message(message.chat.id, f'{word_1}', parse_mode="html")
                bot.register_next_step_handler(message, alias_func_1)
        else:
            contact = message.text.strip()
            cursor.execute(f"UPDATE alias_users SET contact = '{contact}' WHERE user_id = {message.chat.id}")
            bot.send_sticker(message.chat.id, random.choice(contact_stickers))
            bot.send_message(message.chat.id,'Замечательно, теперь вам предстоит ответить на несколько вопросов, которые помогут найти наиболее близких вам людей, желаем приятной игры🤗')
            bot.send_message(message.chat.id, f'{word_1}', parse_mode="html")
            bot.register_next_step_handler(message, alias_func_1)
        connection.commit()
        cursor.close()
        connection.close()
    except:
        bot.send_message(message.chat.id,'Немного непонятно, напишите пожалуйста именно какой нибудь <b>текст</b> 😊', parse_mode="html")
        bot.register_next_step_handler(message, contact_func)
    
@bot.message_handler()
def alias_func_1(message):
    try:
        mess = message.text.strip()
        connection = sqlite3.connect(db_name)
        cursor = connection.cursor()
        if message.text.strip() == '-':
            cursor.execute(f"SELECT alias_answer_1 FROM alias_users WHERE user_id = {message.chat.id}" )
            alias_answer_1 = cursor.fetchall()
            if alias_answer_1[0][0] == None:
                bot.send_message(message.chat.id,'Похоже вы еще не играли и ваших данных нет, пожалуйста напишите ваш ответ😊')
                bot.register_next_step_handler(message, alias_func_1)
                cursor.close()
                connection.close()
                return
        else:
            alias_answer_1 = message.text.strip().lower()
            if len(alias_answer_1) < min_length:
                bot.send_message(message.chat.id, 'Напишите пожалуйста ваш ответ поразвернутей😌')
                bot.register_next_step_handler(message, alias_func_1)
                cursor.close()
                connection.close()
                return
            cursor.execute(f"UPDATE alias_users SET alias_answer_1 = '{alias_answer_1}' WHERE user_id = {message.chat.id}")
            embedding_1 = model.encode(alias_answer_1)
            cursor.execute(f"UPDATE alias_users SET embedding_1 = '{embedding_1}' WHERE user_id = {message.chat.id}")
        bot.send_message(message.chat.id, f'{word_2}', parse_mode="html")
        bot.register_next_step_handler(message, alias_func_2)
        connection.commit()
        cursor.close()
        connection.close()
    except:
        bot.send_message(message.chat.id,'Немного непонятно, напишите пожалуйста именно какой нибудь <b>текст</b> 😊', parse_mode="html")
        bot.register_next_step_handler(message, alias_func_1)

@bot.message_handler()
def alias_func_2(message):
    try:
        mess = message.text.strip()
        connection = sqlite3.connect(db_name)
        cursor = connection.cursor()
        if message.text.strip() == '-':
            cursor.execute(f"SELECT alias_answer_2 FROM alias_users WHERE user_id = {message.chat.id}" )
            alias_answer_2 = cursor.fetchall()
            if alias_answer_2[0][0] == None:
                bot.send_message(message.chat.id,'Похоже вы еще не играли и ваших данных нет, пожалуйста напишите ваш ответ😊')
                bot.register_next_step_handler(message, alias_func_2)
                cursor.close()
                connection.close()
                return
        else:
            alias_answer_2 = message.text.strip().lower()
            if len(alias_answer_2) < min_length:
                bot.send_message(message.chat.id, 'Напишите пожалуйста ваш ответ поразвернутей😌')
                bot.register_next_step_handler(message, alias_func_2)
                cursor.close()
                connection.close()
                return
            cursor.execute(f"UPDATE alias_users SET alias_answer_2 = '{alias_answer_2}' WHERE user_id = {message.chat.id}")
            embedding_2 = model.encode(alias_answer_2)
            cursor.execute(f"UPDATE alias_users SET embedding_2 = '{embedding_2}' WHERE user_id = {message.chat.id}")
        bot.send_message(message.chat.id, f'{word_3}', parse_mode="html")
        bot.register_next_step_handler(message, alias_func_3)
        connection.commit()
        cursor.close()
        connection.close()
    except:
        bot.send_message(message.chat.id,'Немного непонятно, напишите пожалуйста именно какой нибудь <b>текст</b> 😊', parse_mode="html")
        bot.register_next_step_handler(message, alias_func_2)

@bot.message_handler()
def alias_func_3(message):
    try:
        mess = message.text.strip()
        connection = sqlite3.connect(db_name)
        cursor = connection.cursor()
        if message.text.strip() == '-':
            cursor.execute(f"SELECT alias_answer_3 FROM alias_users WHERE user_id = {message.chat.id}" )
            alias_answer_3 = cursor.fetchall()
            if alias_answer_3[0][0] == None:
                bot.send_message(message.chat.id,'Похоже вы еще не играли и ваших данных нет, пожалуйста напишите ваш ответ😊')
                bot.register_next_step_handler(message, alias_func_3)
                cursor.close()
                connection.close() 
                return
        else:
            alias_answer_3 = message.text.strip().lower()
            if len(alias_answer_3) < min_length:
                bot.send_message(message.chat.id, 'Напишите пожалуйста ваш ответ поразвернутей😌')
                bot.register_next_step_handler(message, alias_func_3)
                cursor.close()
                connection.close()
                return
            cursor.execute(f"UPDATE alias_users SET alias_answer_3 = '{alias_answer_3}' WHERE user_id = {message.chat.id}")
            embedding_3 = model.encode(alias_answer_3)
            cursor.execute(f"UPDATE alias_users SET embedding_3 = '{embedding_3}' WHERE user_id = {message.chat.id}")
        bot.send_message(message.chat.id, f'{word_4}', parse_mode="html")
        bot.register_next_step_handler(message, alias_func_4)
        connection.commit()
        cursor.close()
        connection.close()
    except:
        bot.send_message(message.chat.id,'Немного непонятно, напишите пожалуйста именно какой нибудь <b>текст</b> 😊', parse_mode="html")
        bot.register_next_step_handler(message, alias_func_3)
    
@bot.message_handler()
def alias_func_4(message):
    try:
        mess = message.text.strip()
        connection = sqlite3.connect(db_name)
        cursor = connection.cursor()
        if message.text.strip() == '-':
            cursor.execute(f"SELECT alias_answer_4 FROM alias_users WHERE user_id = {message.chat.id}" )
            alias_answer_4 = cursor.fetchall()
            if alias_answer_4[0][0] == None:
                bot.send_message(message.chat.id,'Похоже вы еще не играли и ваших данных нет, пожалуйста напишите ваш ответ😊')
                bot.register_next_step_handler(message, alias_func_4)
                cursor.close()
                connection.close() 
                return
        else:
            alias_answer_4 = message.text.strip().lower()
            if len(alias_answer_4) < min_length:
                bot.send_message(message.chat.id, 'Напишите пожалуйста ваш ответ поразвернутей😌')
                bot.register_next_step_handler(message, alias_func_4)
                cursor.close()
                connection.close()
                return
            cursor.execute(f"UPDATE alias_users SET alias_answer_4 = '{alias_answer_4}' WHERE user_id = {message.chat.id}")
            embedding_4 = model.encode(alias_answer_4)
            cursor.execute(f"UPDATE alias_users SET embedding_4 = '{embedding_4}' WHERE user_id = {message.chat.id}")
        answer_sticker_1 = random.choice(answer_stickers_1)
        bot.send_sticker(message.chat.id, answer_sticker_1)
        #bot.send_message(message.chat.id, f'"А что до мысли — от ее игры \nПорой зависят целые миры..." \nУдачного продолжения🙃')
        bot.send_message(message.chat.id, f'{word_5}', parse_mode="html")
        bot.register_next_step_handler(message, alias_func_5)
        connection.commit()
        cursor.close()
        connection.close()
    except:
        bot.send_message(message.chat.id,'Немного непонятно, напишите пожалуйста именно какой нибудь <b>текст</b> 😊', parse_mode="html")
        bot.register_next_step_handler(message, alias_func_4)

@bot.message_handler()
def alias_func_5(message):
    try:
        mess = message.text.strip()
        connection = sqlite3.connect(db_name)
        cursor = connection.cursor()
        if message.text.strip() == '-':
            cursor.execute(f"SELECT alias_answer_5 FROM alias_users WHERE user_id = {message.chat.id}" )
            alias_answer_5 = cursor.fetchall()
            if alias_answer_5[0][0] == None:
                bot.send_message(message.chat.id,'Похоже вы еще не играли и ваших данных нет, пожалуйста напишите ваш ответ😊')
                bot.register_next_step_handler(message, alias_func_5)
                cursor.close()
                connection.close() 
                return
        else:
            alias_answer_5 = message.text.strip().lower()
            if len(alias_answer_5) < min_length:
                bot.send_message(message.chat.id, 'Напишите пожалуйста ваш ответ поразвернутей😌')
                bot.register_next_step_handler(message, alias_func_5)
                cursor.close()
                connection.close()
                return
            cursor.execute(f"UPDATE alias_users SET alias_answer_5 = '{alias_answer_5}' WHERE user_id = {message.chat.id}")
            embedding_5 = model.encode(alias_answer_5)
            cursor.execute(f"UPDATE alias_users SET embedding_5 = '{embedding_5}' WHERE user_id = {message.chat.id}")    
        bot.send_message(message.chat.id, f'{word_6}', parse_mode="html")
        bot.register_next_step_handler(message, alias_func_6)
        connection.commit()
        cursor.close()
        connection.close()
    except:
        bot.send_message(message.chat.id,'Немного непонятно, напишите пожалуйста именно какой нибудь <b>текст</b> 😊', parse_mode="html")
        bot.register_next_step_handler(message, alias_func_5)

@bot.message_handler()
def alias_func_6(message):
    try:
        mess = message.text.strip()
        connection = sqlite3.connect(db_name)
        cursor = connection.cursor()
        if message.text.strip() == '-':
            cursor.execute(f"SELECT alias_answer_6 FROM alias_users WHERE user_id = {message.chat.id}" )
            alias_answer_6 = cursor.fetchall()
            if alias_answer_6[0][0] == None:
                bot.send_message(message.chat.id,'Похоже вы еще не играли и ваших данных нет, пожалуйста напишите ваш ответ😊')
                bot.register_next_step_handler(message, alias_func_6)
                cursor.close()
                connection.close() 
                return
        else:
            alias_answer_6 = message.text.strip().lower()
            if len(alias_answer_6) < min_length:
                bot.send_message(message.chat.id, 'Напишите пожалуйста ваш ответ поразвернутей😌')
                bot.register_next_step_handler(message, alias_func_6)
                cursor.close()
                connection.close()
                return
            cursor.execute(f"UPDATE alias_users SET alias_answer_6 = '{alias_answer_6}' WHERE user_id = {message.chat.id}")
            embedding_6 = model.encode(alias_answer_6)
            cursor.execute(f"UPDATE alias_users SET embedding_6 = '{embedding_6}' WHERE user_id = {message.chat.id}")
        bot.send_message(message.chat.id, f'{word_7}', parse_mode="html")
        bot.register_next_step_handler(message, alias_func_7)
        connection.commit()
        cursor.close()
        connection.close()
    except:
        bot.send_message(message.chat.id,'Немного непонятно, напишите пожалуйста именно какой нибудь <b>текст</b> 😊', parse_mode="html")
        bot.register_next_step_handler(message, alias_func_6)

@bot.message_handler()
def alias_func_7(message):
    try:
        mess = message.text.strip()
        connection = sqlite3.connect(db_name)
        cursor = connection.cursor()
        if message.text.strip() == '-':
            cursor.execute(f"SELECT alias_answer_7 FROM alias_users WHERE user_id = {message.chat.id}" )
            alias_answer_7 = cursor.fetchall()
            if alias_answer_7[0][0] == None:
                bot.send_message(message.chat.id,'Похоже вы еще не играли и ваших данных нет, пожалуйста напишите ваш ответ😊')
                bot.register_next_step_handler(message, alias_func_7)
                cursor.close()
                connection.close() 
                return
        else:
            alias_answer_7 = message.text.strip().lower()
            if len(alias_answer_7) < min_length:
                bot.send_message(message.chat.id, 'Напишите пожалуйста ваш ответ поразвернутей😌')
                bot.register_next_step_handler(message, alias_func_7)
                cursor.close()
                connection.close()
                return
            cursor.execute(f"UPDATE alias_users SET alias_answer_7 = '{alias_answer_7}' WHERE user_id = {message.chat.id}")
            embedding_7 = model.encode(alias_answer_7)
            cursor.execute(f"UPDATE alias_users SET embedding_7 = '{embedding_7}' WHERE user_id = {message.chat.id}")
        answer_sticker_2 = random.choice(answer_stickers_2)
        bot.send_sticker(message.chat.id, answer_sticker_2)
        bot.send_message(message.chat.id, f'{word_8}', parse_mode="html")
        bot.register_next_step_handler(message, alias_func_8)
        connection.commit()
        cursor.close()
        connection.close()
    except:
        bot.send_message(message.chat.id,'Немного непонятно, напишите пожалуйста именно какой нибудь <b>текст</b> 😊', parse_mode="html")
        bot.register_next_step_handler(message, alias_func_7)

@bot.message_handler()
def alias_func_8(message):
    try:
        mess = message.text.strip()
        connection = sqlite3.connect(db_name)
        cursor = connection.cursor()
        if message.text.strip() == '-':
            cursor.execute(f"SELECT alias_answer_8 FROM alias_users WHERE user_id = {message.chat.id}" )
            alias_answer_8 = cursor.fetchall()
            if alias_answer_8[0][0] == None:
                bot.send_message(message.chat.id,'Похоже вы еще не играли и ваших данных нет, пожалуйста напишите ваш ответ😊')
                bot.register_next_step_handler(message, alias_func_8)
                cursor.close()
                connection.close() 
                return
        else:
            alias_answer_8 = message.text.strip().lower()
            if len(alias_answer_8) < min_length:
                bot.send_message(message.chat.id, 'Напишите пожалуйста ваш ответ поразвернутей😌')
                bot.register_next_step_handler(message, alias_func_8)
                cursor.close()
                connection.close()
                return
            cursor.execute(f"UPDATE alias_users SET alias_answer_8 = '{alias_answer_8}' WHERE user_id = {message.chat.id}")
            embedding_8 = model.encode(alias_answer_8)
            cursor.execute(f"UPDATE alias_users SET embedding_8 = '{embedding_8}' WHERE user_id = {message.chat.id}")
        bot.send_message(message.chat.id, f'{word_9}', parse_mode="html")
        bot.register_next_step_handler(message, alias_func_9)
        connection.commit()
        cursor.close()
        connection.close()
    except:
        bot.send_message(message.chat.id,'Немного непонятно, напишите пожалуйста именно какой нибудь <b>текст</b> 😊', parse_mode="html")
        bot.register_next_step_handler(message, alias_func_8)

@bot.message_handler()
def alias_func_9(message):
    try:
        mess = message.text.strip()
        connection = sqlite3.connect(db_name)
        cursor = connection.cursor()
        if message.text.strip() == '-':
            cursor.execute(f"SELECT alias_answer_9 FROM alias_users WHERE user_id = {message.chat.id}" )
            alias_answer_9 = cursor.fetchall()
            if alias_answer_9[0][0] == None:
                bot.send_message(message.chat.id,'Похоже вы еще не играли и ваших данных нет, пожалуйста напишите ваш ответ😊')
                bot.register_next_step_handler(message, alias_func_9)
                cursor.close()
                connection.close() 
                return
        else:
            alias_answer_9 = message.text.strip().lower()
            if len(alias_answer_9) < min_length:
                bot.send_message(message.chat.id, 'Напишите пожалуйста ваш ответ поразвернутей😌')
                bot.register_next_step_handler(message, alias_func_9)
                cursor.close()
                connection.close()
                return
            cursor.execute(f"UPDATE alias_users SET alias_answer_9 = '{alias_answer_9}' WHERE user_id = {message.chat.id}")
            embedding_9 = model.encode(alias_answer_9)
            cursor.execute(f"UPDATE alias_users SET embedding_9 = '{embedding_9}' WHERE user_id = {message.chat.id}")
        bot.send_message(message.chat.id, f'{word_10}', parse_mode="html")
        connection.commit()
        cursor.close()
        connection.close()
        bot.register_next_step_handler(message, alias_func_10)
    except:
        bot.send_message(message.chat.id,'Немного непонятно, напишите пожалуйста именно какой нибудь <b>текст</b> 😊', parse_mode="html")
        bot.register_next_step_handler(message, alias_func_9)

@bot.message_handler()
def alias_func_10(message):
    try:
        mess = message.text.strip()
        connection = sqlite3.connect(db_name)
        cursor = connection.cursor()
        if message.text.strip() == '-':
            cursor.execute(f"SELECT alias_answer_10 FROM alias_users WHERE user_id = {message.chat.id}" )
            alias_answer_10 = cursor.fetchall()
            if alias_answer_10[0][0] == None:
                bot.send_message(message.chat.id,'Похоже вы еще не играли и ваших данных нет, пожалуйста напишите ваш ответ😊')
                bot.register_next_step_handler(message, alias_func_10)
                cursor.close()
                connection.close() 
                return
        else:
            alias_answer_10 = message.text.strip().lower()
            if len(alias_answer_10) < min_length:
                bot.send_message(message.chat.id, 'Напишите пожалуйста ваш ответ поразвернутей😌')
                bot.register_next_step_handler(message, alias_func_10)
                cursor.close()
                connection.close()
                return
            cursor.execute(f"UPDATE alias_users SET alias_answer_10 = '{alias_answer_10}' WHERE user_id = {message.chat.id}")
            embedding_10 = model.encode(alias_answer_10)
            cursor.execute(f"UPDATE alias_users SET embedding_10 = '{embedding_10}' WHERE user_id = {message.chat.id}")
        #gif = open("hangover_gif.mp4", 'rb')
        #bot.send_animation(message.chat.id, gif)
        #bot.send_message(message.chat.id, 'Замечательно, ваши ответы обработаны, теперь поищем ваших единомышленников, рассчет и поиск может занять несколько минут💬⏳ так что не скучайте пока:)')
        connection.commit()
        cursor.close()
        connection.close()
        results_func(message, message.chat.id, alias_num)
    except:
        bot.send_message(message.chat.id,'Немного непонятно, напишите пожалуйста именно какой нибудь <b>текст</b> 😊', parse_mode="html")
        bot.register_next_step_handler(message, alias_func_10)
    
@bot.message_handler()
def show_words_or_play_func(message):
    try:
        choice = message.text.strip().lower()
        if choice == 'play':
            bot.send_sticker(message.chat.id, random.choice(hello_stickers))
            #bot.register_next_step_handler(message, play_or_show_func)
            bot.send_message(message.chat.id, 'Здравствуйте дорогие друзья)👋 \nДобро пожаловать в \n<b>Dates Soulmates AI</b> или \n<b>Родственные Души ИИ</b>✨ \n\nНадеемся тебе понравится✌', parse_mode="html")
            bot.send_message(message.chat.id, ''' Залог успешных отношений во многом это общие взгляды, поэтому интересно было бы найти кого то кто мыслит подобно вам.🙃💫
                \nСыграйте в небольшой квест, ответьте на 10 вопросов и на основании ваших ответов, и применения к ним глубокой нейронной сети класса родственного к GPT, мы сможем найти замечательные пары с близкими к вам взглядам.
                \nНу что же давайте сыграем:)🎡''')
            bot.send_message(message.chat.id, '✨')
            try:
                connection = sqlite3.connect(db_name)
                cursor = connection.cursor()
                user_data = pd.read_sql(f"SELECT * FROM alias_users WHERE user_id = {message.chat.id}", connection)
                bot.send_message(message.chat.id,'Так как вы уже играли если хотите пропустить какой то вопрос или заполнение имени и контакта просто напишите - ')
            finally:    
                bot.send_message(message.chat.id,'Для начала напиши свое имя, чтобы его смогли увидеть похожие игроки ✏️')
                bot.register_next_step_handler(message, save_name_func)
                connection.commit()
                cursor.close()
                connection.close()
        elif choice == 'show':
            try:
                results_func(message, message.chat.id, alias_num)
            except:
                bot.send_message(message.chat.id,'Похоже вы еще не играли и ваших данных нет, пожалуйста сыграйте)😊')
                bot.send_message(message.chat.id,'Для начала напиши свое имя, чтобы его смогли увидеть похожие игроки ✏️')
                bot.register_next_step_handler(message, save_name_func)
        else:
            try:
                i = int(choice)
                if i >= 0 and i <= max_pairs_show :
                    connection = sqlite3.connect(db_name)
                    cursor = connection.cursor()
                    user_data = pd.read_sql(f"SELECT * FROM alias_users WHERE user_id = {message.chat.id}", connection)
                    user_gender = user_data.loc[0, 'user_gender']
                    if user_gender == 0:
                        search_gender = 1
                    if user_gender == 1:
                        search_gender = 0
                    try:
                        data_by_gender = pd.read_sql(f"SELECT * FROM alias_users WHERE user_gender = {search_gender}", connection)
                        data = pd.concat([user_data,data_by_gender], ignore_index=True)
                    except:
                        data = user_data
                    #Очень важно помнить что мы передаем в calculate_pairs_scores_1 data с выбранным полом, и дальше используем тоже такую data
                    scores_list, pair_id_list = calculate_pairs_scores_1(data, message.chat.id, alias_num)
                    #Записываем парные очки и списки id парных игроков.
                    cursor.execute(f"UPDATE alias_users SET pair_similarity = '{scores_list}', pair_id_list = '{pair_id_list}' WHERE user_id = {message.chat.id}")
                    #data = pd.read_sql("SELECT * FROM alias_users", connection)
                    names_list = data[data.user_id.isin(pair_id_list)]['user_name']
                    contacts_list = data[data.user_id.isin(pair_id_list)]['contact']
                    names_list = np.array(names_list)
                    result_table = np.array([pair_id_list,names_list,contacts_list,scores_list])
                    result_table = result_table.T
                    result_table = result_table[result_table[:,3].argsort()[::-1]]
                    sorted_id, sorted_names, sorted_contacts, sorted_scores, = result_table.T
                    chosen_user_id = sorted_id[i]
                    data = pd.read_sql(f"SELECT * FROM alias_users WHERE user_id = {chosen_user_id}", connection)
                    connection.commit()
                    cursor.close()
                    connection.close()
                    bot.send_message(message.chat.id, f"{data.iloc[0]['user_name']} ответил:")
                    for i in range(1,alias_num+1):
                        bot.send_message(message.chat.id, f'{words[i-1]}', parse_mode="html")
                        bot.send_message(message.chat.id, f"Ответ: {data.iloc[0][f'alias_answer_{i}']}")
                    bot.send_message(message.chat.id,'Чтобы сыграть еще раз напиши <b>play</b> \nА если хочешь посмотреть похожих игроков (вдруг есть изменения), то напиши <b>show</b> ', parse_mode="html")
                    bot.register_next_step_handler(message, play_or_show_func)
                else:
                    bot.send_message(message.chat.id, 'Не подходящий номер, попробуйте еще раз)')
                    bot.register_next_step_handler(message, show_words_or_play_func)
            except:
                bot.send_message(message.chat.id, 'Я вас не понял, напишите пожалуйста еще раз <b>№</b> номер игрока, <b>play</b> или <b>show</b> 😊', parse_mode="html")
                bot.register_next_step_handler(message, show_words_or_play_func)
    except:
        bot.send_message(message.chat.id,'Немного непонятно, напишите пожалуйста именно какой нибудь <b>текст</b>😊', parse_mode="html")
        bot.register_next_step_handler(message, show_words_or_play_func)


bot.polling(non_stop=True)