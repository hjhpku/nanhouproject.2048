# 单循环赛工具
# 排名表现在以文件名作为AI名显示

import time


def main(playersPath=None,
         playerGeneratorsPath=None,
         savepath=None,
         livequeue=None,
         toSave=True,
         toReport=True,
         toGet=False,
         debug=True,
         REPEAT=10,
         MAXTIME=5,
         ROUNDS=500):
    """
    主函数
    -> 参数: savepath 比赛文件夹的保存路径, 支持相对路径, 支持函数返回值, 默认为在当前目录创建
    -> 参数: playersPath AI存放处
    -> 参数: playerGeneratorsPath AI生成器存放处(未完成)
    -> 参数: livequeue 直播进程通讯用的队列
    -> 参数: toSave 是否保存对局记录
    -> 参数: toReport 是否生成统计报告
    -> 参数: toGet 是否返回平台对象
    -> 参数: debug 是否打印报错信息
    -> 参数: REPEAT 单循环轮数
    -> 参数: MAXTIME 总时间限制
    -> 参数: ROUNDS 总回合数


    """

    '''
    第一部分, 构建存放log文件的文件夹
    '''

    import os
    from pathlib import Path

    try:
        from _plat import Platform
    except ModuleNotFoundError as exc:
        if exc.name != '_plat':
            raise
        from plat import Platform

    if savepath is None:
        savepath = '.'
    if callable(savepath):
        match = savepath()
    elif isinstance(savepath, str):
        match = savepath
    match = str(Path(match) / time.strftime('%Y-%m-%d %H-%M-%S', time.localtime()))

    '''
    第二部分, 导入模块并准备成绩记录
    '''

    # 导入全部ai模块
    import sys
    Players = []
    playerList = []
    ###
    nameList = []
    ###
    for root, dirs, files in os.walk(playersPath):
        for file in files:
            if os.path.splitext(file)[-1] == '.py':
                playerList.append(os.path.join(root, file))
                nameList.append(os.path.splitext(os.path.basename(file))[0])

    if len(playerList) < 2:
        raise ValueError("At least two trusted player modules are required.")
    print("players: ", ", ".join(nameList))

    time0 = [0 for count in range(len(playerList))]
    for count in range(len(playerList)):
        if isinstance(playerList[count], tuple):  # 指定初始时间
            time0[count] = playerList[count][1]
            playerList[count] = playerList[count][0]
        if isinstance(playerList[count], str):  # 路径
            path = playerList[count]
            sys.path.insert(0, os.path.dirname(os.path.abspath(path)))
            module = os.path.splitext(os.path.basename(path))[0]
            Players.append(__import__(module).Player)
            sys.path.pop(0)
            del sys.modules[module]
        else:  # 已读取的类
            Players.append(playerList[count])

    Path(match).parent.mkdir(parents=True, exist_ok=True)
    os.mkdir(match)

    # 进行成绩记录的准备    
    matchResults = {'basic': [], 'exception': []}
    playerResults = [{True: {'win': [],
                             'tie': [],
                             'lose': [],
                             'violate': [],
                             'timeout': [],
                             'error': [],
                             'time': []},
                      False: {'win': [],
                              'tie': [],
                              'lose': [],
                              'violate': [],
                              'timeout': [],
                              'error': [],
                              'time': []},
                      'path': playerList[count]} for count in range(len(playerList))]

    def update(matchResults, playerResults, result):  # 更新成绩记录
        matchResults['basic'].append('name: %s -> player%d to player%d -> %d rounds'
                                     % (result['name'],
                                        result[True]['index'][0],
                                        result[False]['index'][0],
                                        result['rounds']))
        matchResults['exception'].append((result['name'], result[True]['exception'], result[False]['exception']))
        for isFirst in [True, False]:
            for _ in result[isFirst]:
                if _ not in ['index', 'exception'] and result[isFirst][_]:
                    playerResults[result[isFirst]['index'][0]][isFirst][_].append(
                        (result['name'] + ':player' + str(result[not isFirst]['index'][0])) if _ != 'time' else
                        result[isFirst]['time'])

    '''
    第三部分, 比赛
    '''

    # 开始游戏, 单循环先后手多次比赛
    kwargs = {'match': match,
              'livequeue': livequeue,
              'toSave': toSave,
              'MAXTIME': MAXTIME,
              'ROUNDS': ROUNDS}
    platforms = {}
    for count1 in range(len(playerList)):
        for count2 in range(count1 + 1, len(playerList)):
            platforms[(count1, count2)] = []
            platforms[(count2, count1)] = []
            for _ in range(REPEAT):
                for isFirst in [True, False]:
                    counts = (count1, count2) if isFirst else (count2, count1)
                    trueCount, falseCount = counts
                    platforms[counts].append(Platform({True: {'player': object.__new__(Players[trueCount]),
                                                              'path': playerList[trueCount],
                                                              'time': time0[trueCount],
                                                              'time0': time0[trueCount],
                                                              'error': False,
                                                              'exception': None,
                                                              'index': (trueCount, True)},
                                                       False: {'player': object.__new__(Players[falseCount]),
                                                               'path': playerList[falseCount],
                                                               'time': time0[falseCount],
                                                               'time0': time0[falseCount],
                                                               'error': False,
                                                               'exception': None,
                                                               'index': (falseCount, False)}}, **kwargs))
                    update(matchResults, playerResults, platforms[counts][-1].play())
                    time.sleep(1)
    # array = platforms[(0,1)][0].getArray()
    '''
    第四部分, 统计比赛结果
    '''

    # 统计全部比赛并归档到一个总文件中
    if toReport:
        offensiveWinRate = {}
        defensiveWinRate = {}
        # f = open('%s/_array.txt' % match,'w')
        # f.write('ARRAY: %s\n' % str(array))
        # f.close()
        f = open('%s/_total.txt' % match, 'w')
        f.write('=' * 50 + '\n')
        for count in range(len(playerList)):
            f.write('player%s: %s\n\n' % (count, playerResults[count]['path']))
        # f.write('total matches: %d\n' % len(matchResults['basic']))
        # f.write('\n'.join(matchResults['basic']))
        # f.write('\n' + '=' * 50 + '\n')
        f.flush()
        for count in range(len(playerList)):
            player = playerResults[count][True]
            offensiveWinRate[count] = 100 * len(player['win']) / REPEAT / (len(playerResults) - 1)
            player = playerResults[count][False]
            defensiveWinRate[count] = 100 * len(player['win']) / REPEAT / (len(playerResults) - 1)
        f.write('\n' + '=' * 17 + 'offensiveRanking' + '=' * 17 + '\n')
        print('\n' + '=' * 17 + 'offensiveRanking' + '=' * 17 + '\n')
        for ai in sorted(offensiveWinRate.items(), key=lambda item: item[1], reverse=True):
            f.write('%s: %.2f' % (nameList[ai[0]], ai[1]))
            f.write('%\n')
            print('%s: %.2f' % (nameList[ai[0]], ai[1]))
        f.write('\n' + '=' * 17 + 'defensiveRanking' + '=' * 17 + '\n')
        print('\n' + '=' * 17 + 'defensiveRanking' + '=' * 17 + '\n')
        for ai in sorted(defensiveWinRate.items(), key=lambda item: item[1], reverse=True):
            f.write('%s: %.2f' % (nameList[ai[0]], ai[1]))
            f.write('%\n')
            print('%s: %.2f' % (nameList[ai[0]], ai[1]))
        f.write('\n' + '=' * 50 + '\n')
        f.flush()

        for count in range(len(playerList)):
            f.write('player%s from path %s\n\n' % (count, playerResults[count]['path']))
            player = playerResults[count][True]
            f.write('''offensive cases:
        average time: %.3f
        win rate: %.2f%%
        win: %d at
            %s
        lose: %d at
            %s
        tie: %d at
            %s
        violate: %d at
            %s
        timeout: %d at
            %s
        error: %d at
            %s
''' % (sum(player['time']) / len(player['time']) if player['time'] != [] else 0,
       100 * len(player['win']) / REPEAT / (len(playerResults) - 1),
       len(player['win']),
       '\n            '.join(player['win']),
       len(player['lose']),
       '\n            '.join(player['lose']),
       len(player['tie']),
       '\n            '.join(player['tie']),
       len(player['violate']),
       '\n            '.join(player['violate']),
       len(player['timeout']),
       '\n            '.join(player['timeout']),
       len(player['error']),
       '\n            '.join(player['error'])))
            player = playerResults[count][False]
            f.write('''defensive cases:
        average time: %.3f
        win rate: %.2f%%
        win: %d at
            %s
        lose: %d at
            %s
        tie: %d at
            %s
        violate: %d at
            %s
        timeout: %d at
            %s
        error: %d at
            %s
''' % (sum(player['time']) / len(player['time']) if player['time'] != [] else 0,
       100 * len(player['win']) / REPEAT / (len(playerResults) - 1),
       len(player['win']),
       '\n            '.join(player['win']),
       len(player['lose']),
       '\n            '.join(player['lose']),
       len(player['tie']),
       '\n            '.join(player['tie']),
       len(player['violate']),
       '\n            '.join(player['violate']),
       len(player['timeout']),
       '\n            '.join(player['timeout']),
       len(player['error']),
       '\n            '.join(player['error'])))
            f.write('=' * 50 + '\n')
            f.flush()
        f.close()

    # 打印报错信息
    if debug:
        f = open('%s/_Exceptions.txt' % match, 'w')
        for metamatch in matchResults['exception']:
            f.write('-> %s\n\n' % metamatch[0])
            f.write('offensive:\n')
            f.write(metamatch[1] if metamatch[1] else 'pass\n')
            f.write('\ndefensive:\n')
            f.write(metamatch[2] if metamatch[2] else 'pass\n')
            f.write('=' * 50 + '\n')
            f.flush()
        f.close()

    # 返回全部平台
    # if toGet: return platforms



if __name__ == '__main__':
    import argparse
    from pathlib import Path

    parser = argparse.ArgumentParser(description='Run the 2020 offline round-robin benchmark.')
    parser.add_argument('players', type=Path, help='directory containing trusted Player modules')
    parser.add_argument('output', type=Path, help='parent directory for new local result files')
    parser.add_argument('--repeat', type=int, default=10, help='games per pairing and side')
    parser.add_argument('--max-time', type=float, default=10, help='seconds per player per game')
    parser.add_argument('--rounds', type=int, default=500, help='maximum rounds per game')
    args = parser.parse_args()
    if not args.players.is_dir():
        parser.error('players must be an existing directory')
    if args.repeat < 1 or args.rounds < 1 or not 0 < args.max_time < float('inf'):
        parser.error('repeat, max-time and rounds must be positive and finite')
    try:
        main(playersPath=str(args.players), savepath=str(args.output),
             REPEAT=args.repeat, MAXTIME=args.max_time, ROUNDS=args.rounds)
    except ModuleNotFoundError as exc:
        if exc.name not in {'plat', 'constants'}:
            raise
        parser.exit(2, 'The compatible 2020 offline platform and constants must be on PYTHONPATH.\n')
    except ValueError as exc:
        parser.error(str(exc))
