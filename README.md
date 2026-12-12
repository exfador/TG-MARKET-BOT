![Telegram Gifts](https://raw.githubusercontent.com/exfador/exfador/fdb1a880080dd2e3558e6246f057c2256d9ee6ba/assets/cxh-TG-MARKET-BOT.png)

# Цены на подарки Telegram в Stars

Выберите подарок в каталоге, чтобы посмотреть предложения на вторичном рынке. Для сравнения нескольких подарков бот найдёт минимальную цену каждого из них.

## Как читать цены

Допустим, один подарок продают за **420 и 500 Stars**, а второй выставлен только за другую валюту. В подборку попадёт первый подарок по цене **420 Stars**. Это условный пример.

> [!NOTE]
> Бот учитывает только объявления с ценой в Stars. Если подарок не попал в список, предложений в этой валюте могло не быть. Перед покупкой проверьте текущую цену в Telegram.

## Запуск

Установите зависимости из [<img src="https://raw.githubusercontent.com/exfador/exfador/b1d9eb9efe112dee19326035ee62d0e062d17ce2/assets/buttons/text-requirements-txt-b1eb.svg" alt="requirements.txt" align="absmiddle">](requirements.txt) в отдельном окружении Python.

```bash
python -m pip install -r requirements.txt
```

Для запуска нужны локальные настройки Telegram. Их обработка описана в [<img src="https://raw.githubusercontent.com/exfador/exfador/b1d9eb9efe112dee19326035ee62d0e062d17ce2/assets/buttons/text-module-konfiguratsii-7f46.svg" alt="модуле конфигурации" align="absmiddle">](core/). Не публикуйте личные данные доступа в репозитории или в обсуждениях.

```bash
python main.py
```

Откройте диалог с ботом и отправьте `/start`.

## Где искать логику

- [<img src="https://raw.githubusercontent.com/exfador/exfador/b1d9eb9efe112dee19326035ee62d0e062d17ce2/assets/buttons/text-katalog-i-tseny-d117.svg" alt="Каталог и цены" align="absmiddle">](services/gift_fetcher.py) — загрузка объявлений, сравнение цен и форматирование Stars.
- [<img src="https://raw.githubusercontent.com/exfador/exfador/b1d9eb9efe112dee19326035ee62d0e062d17ce2/assets/buttons/text-sostoyanie-bota-b7e6.svg" alt="Состояние бота" align="absmiddle">](services/state_store.py) — хранение состояния между действиями.
- [<img src="https://raw.githubusercontent.com/exfador/exfador/b1d9eb9efe112dee19326035ee62d0e062d17ce2/assets/buttons/text-klaviatury-282f.svg" alt="Клавиатуры" align="absmiddle">](keyboards/) — кнопки для навигации по каталогу.
