"""Native player screens. Shared game handlers remain the source of rules and permissions."""
import json
import re
from flask import Blueprint, abort, request, session, make_response
from werkzeug.exceptions import HTTPException
from turntables.items_plus import public_data


class Live:
    """Функции сайта — такими, какие они в момент вызова. Модули, подключённые позже, заменяют часть из них своими (поле
    убирает из combat_state спрятанных участников боя): снимок на момент подключения отдавал игроку прежние, без этих правок."""

    def __init__(self, core):
        self.__dict__["core"] = core

    def __getattr__(self, name):
        try:
            return self.core[name]
        except KeyError:
            raise AttributeError(name) from None


def register(app, core):
    A = Live(core)
    bp = Blueprint('native_player', __name__, url_prefix='/api/player')

    @bp.before_request
    def require_player():
        if not A.player_api_user():
            return {'error': 'Войдите как игрок.'}, 401

    @bp.errorhandler(HTTPException)
    def error(exc):
        return {'error': exc.description}, exc.code

    def campaign(cid, member=False):
        c = A.get_campaign(cid)
        if member and not A.can_see_campaign(cid):
            abort(403)
        return c

    def native(value):
        if isinstance(value, dict):
            return {k: native(v) for k, v in value.items()}
        if isinstance(value, (list, tuple, set)):
            return [native(v) for v in value]
        return None if callable(value) else value          # правила умений хранят функции — наружу им незачем

    @bp.get('/characters/<int:chid>')
    def character(chid):
        ch = A.get_character(chid)
        campaign(ch['campaign_id'])
        if not A.sees_all(ch):
            abort(403)
        inv = A.inventory_view(ch, A.can_edit(ch))
        inv['effective_ac'] = A.character_ac(ch)['value']
        passport = A.class_passport(ch)
        for p in [passport, *passport.get('parts', [])] if passport else []:
            p.pop('k', None)                                 # расчёт уже есть в calc
        return native({'id': chid, 'name': ch['name'], 'data': ch['data'], 'calc': ch['calc'],
                'inventory': inv, 'checks': A.check_payload(ch), 'passport': passport,
                'editable': A.can_edit(ch), 'can_act': A.can_act_char(ch)})

    def without_secrets(v):
        """Предметы внутри вариантов действий — глазами игрока: что скрыто в неопознанном и проклятом, наружу не идёт."""
        if isinstance(v, dict):
            return {k: (public_data(x) if k == 'data' and isinstance(x, dict) and not A.is_admin() else without_secrets(x)) for k, x in v.items()}
        return [without_secrets(x) for x in v] if isinstance(v, (list, tuple)) else v

    @bp.get('/characters/<int:chid>/actions')
    def actions(chid):
        ch = A.get_character(chid)
        c = campaign(ch['campaign_id'])
        if not A.can_act_char(ch, c):
            abort(403)
        options = A.actor_options(f'pc:{chid}', c['id'])
        options.pop('ch', None)
        options = without_secrets(options)
        return native({'options': options, 'targets': A.action_participants(c),
                       'conditions': A.conds_for(c['id'])['conditions'], 'effects': A.EFFECTS})

    def track(chid):
        allowed = {'conc_start', 'conc_end', 'conc_ok', 'conc_fail', 'death_roll', 'exhaustion',
                   'cond_remove', 'pact', 'res_add', 'res_presets', 'res_remove', 'ac_add', 'ac_remove'}
        op = request.form.get('op')
        if op not in allowed:
            abort(400, 'Неизвестное действие.')
        if op == 'death_roll':
            roll = request.form.get('roll', type=int)
            if roll is None or not 1 <= roll <= 20:
                abort(400, 'Введите число от 1 до 20.')
        return A.character_track(chid)

    @bp.get('/campaigns/<int:cid>/combat')
    def combat(cid):
        campaign(cid, True)
        state = A.combat_state(cid)
        if not state:
            return {'combat': None}
        entries = []
        for row in state['entries']:
            # combat_state also holds GM-only values for HTML templates. Never serialize it wholesale.
            item = {k: row.get(k) for k in ('id', 'name', 'kind', 'initiative', 'mine', 'char_id',
                    'can_act', 'can_ini', 'econ', 'ini_bonus')}
            if not row.get('mine'):
                item.pop('ini_bonus', None)
            if row['hp_visible']:
                item.update({k: row.get(k) for k in ('hp', 'hp_max', 'temp', 'death')})
            if row['details_visible']:
                item.update({k: row.get(k) for k in ('conds', 'conc', 'exhaustion')})
            entries.append(item)
        return {'combat': {'entries': entries, 'round': state['round'], 'turn': state['turn'],
                           'timer': state['timer'], 'game_time': state['game_time']}}

    @bp.get('/campaigns/<int:cid>/journal')
    def journal(cid):
        campaign(cid, True)
        return {'threads': [{k: v for k, v in t.items() if k != 'html'} for t in A.journal_data(cid)],
                'kinds': A.JOURNAL_KINDS, 'statuses': A.JOURNAL_STATUSES, 'note_kinds': A.JOURNAL_NOTE_KINDS}

    @bp.get('/campaigns/<int:cid>/loot')
    def loot(cid):
        c = campaign(cid, True)
        return {'items': A.loot_items(cid), 'coins': A.loot_coins(cid), 'deal': A.deal_payload(cid),
                'can_take': A.can_take_loot(c), 'coin_names': A.COINS}

    @bp.get('/campaigns/<int:cid>/handouts')
    def handouts(cid):
        campaign(cid, True)
        return {'items': [{k: v for k, v in h.items() if k != 'row'}
                          for h in A.handout_items(cid, A.current_user()['id'], False)]}

    @bp.get('/messages')
    def messages():
        rows = A.get_db().execute("SELECT m.*, t.read_at FROM gm_messages m JOIN gm_message_to t ON t.message_id=m.id "
                                  "WHERE t.user_id=? AND (m.vanish=0 OR t.read_at='') ORDER BY m.id DESC",
                                  (A.current_user()['id'],))
        return {'messages': [A.message_view(m, {'read_at': m['read_at']}) for m in rows
                             if A.sandbox_visible(A.get_campaign(m['campaign_id']))]}

    @bp.get('/rests/<int:rid>/<int:chid>')
    def rest(rid, chid):
        r, entry, ch = A.rest_entry(rid, chid)
        st = A.load_char_state(chid)
        die, con, left, durable = A.hit_dice_info(ch, st)
        return {'name': ch['name'], 'status': r['status'], 'done': bool(entry['done']),
                'dice': json.loads(entry['dice'] or '[]'), 'die': die, 'con': con, 'left': left, 'durable': durable,
                'pools': A.hit_dice_pools(ch, st)}

    @bp.get('/live')
    def live():
        return A.live()

    @bp.route('/chat', methods=['GET', 'POST'])
    def chat():
        return A.chat_api()

    @bp.get('/wiki')
    def wiki():
        needle = request.args.get('q', '').casefold().strip()
        articles = A.get_db().execute('SELECT title, category FROM articles WHERE is_secret=0 ORDER BY title').fetchall()
        return {'articles': [{'title': a['title'], 'category': a['category']} for a in articles
                             if not needle or needle in a['title'].casefold()][:200]}

    @bp.get('/wiki/<path:title>')
    def article(title):
        a = A.get_article(title)
        if a is None:
            abort(404)
        return {'title': a['title'], 'html': str(A.render_content(A.player_text(a['content']), article=True))}

    # Exact allowlist: never dispatch arbitrary URLs or admin handlers from a mobile command.
    commands = [
        (r'/chat/api', 'chat_api'),
        (r'/character/(\d+)/track', track),
        (r'/campaign/(\d+)/action', 'action'),
        (r'/character/(\d+)/check', 'character_check'),
        (r'/character/(\d+)/items', 'item_add'),
        (r'/character/(\d+)/coins', 'coins_edit'),
        (r'/item/(\d+)', 'item_edit'),
        (r'/item/(\d+)/deposit', 'item_deposit'),
        (r'/campaign/(\d+)/journal/new', 'journal_new'),
        (r'/journal/(\d+)', 'journal_thread'),
        (r'/journal/(\d+)/note', 'journal_note_new'),
        (r'/journal/note/(\d+)', 'journal_note'),
        (r'/campaign/(\d+)/combat/initiative', 'combat_initiative'),
        (r'/campaign/(\d+)/combat/econ', 'combat_econ'),
        (r'/campaign/(\d+)/combat/prompt', 'combat_prompt'),
        (r'/roll/(\d+)/(\d+)', 'roll_answer'),
        (r'/message/(\d+)/read', 'message_read'),
        (r'/handout/(\d+)/view', 'handout_view'),
        (r'/handout/view/(\d+)/end', 'handout_view_end'),
        (r'/rest/(\d+)/(\d+)', 'rest_dice'),
        (r'/campaign/(\d+)/loot', 'loot_action'),
        (r'/campaign/(\d+)/loot/deal', 'loot_deal_action'),
        (r'/toast/(\d+)/dismiss', 'toast_dismiss'),
    ]
    for _, handler in commands:         # имя с опечаткой должно всплыть при запуске сайта, а не в ответе игроку
        if isinstance(handler, str):
            getattr(A, handler)

    @bp.post('/command')
    def command():
        target = request.form.get('target', '')
        for pattern, handler in commands:
            match = re.fullmatch(pattern, target)
            if match:
                session.pop('_flashes', None)
                if isinstance(handler, str):
                    handler = getattr(A, handler)
                response = make_response(handler(*(int(x) for x in match.groups())))
                flashes = session.pop('_flashes', [])
                errors = [text for category, text in flashes if category == 'error']
                if errors:
                    return {'error': '\n'.join(errors)}, 400
                if response.is_json:
                    return response
                if 300 <= response.status_code < 400:
                    return {'ok': True, 'messages': [text for _, text in flashes]}
                if response.status_code >= 400:
                    return {'error': 'Действие отклонено.'}, response.status_code
                return {'ok': True}
        abort(404)

    app.register_blueprint(bp)
