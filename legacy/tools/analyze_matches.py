"""Analyze locally generated logs from the 2020 offline match runner."""

import argparse
import os
from functools import reduce
from pathlib import Path

from chessboard import MyChessboard


def player_name(header):
    path = header.strip().split(" from path ", 1)[-1].replace("\\", "/")
    return Path(path).stem


class PlayerData:
    def __init__(self, name):
        self.name = name
        self.match = [0, 0]
        self.win = [0, 0]
        self.lose = [0, 0]
        self.violate = [0, 0]
        self.timeout = [0, 0]
        self.error = [0, 0]
        self.winRate = [0, 0]
        self.overallWinRate = 0

    def updateWinRate(self):
        sum = 0
        num = 0
        if self.match[0]:
            self.winRate[0] = self.win[0] / self.match[0]
            sum += self.winRate[0]
            num += 1
        if self.match[1]:
            self.winRate[1] = self.win[1] / self.match[1]
            sum += self.winRate[1]
            num += 1
        if num:
            self.overallWinRate = sum / num


def text2board(*lines, array=None):
    stra = [line.split() for line in lines]
    strb = reduce(lambda x, y: x + y, stra)
    board = MyChessboard(None, array)
    for i in range(32):
        board.board[i] = (int(strb[i][1]) * 10 + int(strb[i][2]), (True if strb[i][0] == '+' else False))
    return board


def text2position(string):
    return {'up': 0, 'down': 1, 'left': 2, 'right': 3}[string]


class MatchData:
    def __init__(self, arg, inputType=None, encoding='utf-8-sig'):
        self.player0 = self.player1 = None
        self.timeout = self.violater = self.error = self.winner = None
        self.operations = []
        self.boards = []
        if inputType == 'local':
            #print(arg)
            with open(arg, encoding=encoding) as f:
                self.player0 = player_name(f.readline())
                self.player1 = player_name(f.readline())
                for _ in range(5):
                    f.readline()
                line = f.readline()
                nothing, self.timeout, self.violater, self.error, self.winner, nothing = map(lambda string: 0 if '0' in string else (1 if '1' in string else None), line.split('|'))
                for _ in range(9):
                    f.readline()
                while True:
                    line = f.readline()
                    if not line or line[:2] != '&d':
                        break
                    currentRound = int(line.split('d')[1].split(':')[0])
                    if len(self.operations) < currentRound + 1:
                        self.operations.append([None, None, None, None])
                        self.boards.append([None, None, None, None])
                    if 'position' in line and 'player 0' in line:
                        self.operations[-1][0] = tuple(map(int, line.split('(')[-1].split(')')[0].split(', ')))
                        f.readline()
                        self.boards[-1][0] = text2board(f.readline(), f.readline(), f.readline(), f.readline())
                    elif 'position' in line and 'player 1' in line:
                        self.operations[-1][1] = tuple(map(int, line.split('(')[-1].split(')')[0].split(', ')))
                        f.readline()
                        self.boards[-1][1] = text2board(f.readline(), f.readline(), f.readline(), f.readline())
                    elif 'direction' in line and 'player 0' in line:
                        self.operations[-1][2] = text2position(line.split()[-1])
                        f.readline()
                        self.boards[-1][2] = text2board(f.readline(), f.readline(), f.readline(), f.readline())
                    elif 'direction' in line and 'player 1' in line:
                        self.operations[-1][3] = text2position(line.split()[-1])
                        f.readline()
                        self.boards[-1][3] = text2board(f.readline(), f.readline(), f.readline(), f.readline())
        elif isinstance(arg, MatchData):
            self.player0 = arg.player0
            self.player1 = arg.player1
            self.timeout, self.violater, self.error, self.winner = arg.timeout, arg.violater, arg.error, arg.winner

    def applyToPlayer(self, players):
        if self.player0 not in players.keys():
            players[self.player0] = PlayerData(self.player0)
        if self.player1 not in players.keys():
            players[self.player1] = PlayerData(self.player1)
        players[self.player0].match[0] += 1
        players[self.player1].match[1] += 1
        if self.timeout == 0:
            players[self.player0].timeout[0] += 1
        elif self.timeout == 1:
            players[self.player1].timeout[1] += 1
        if self.violater == 0:
            players[self.player0].violater[0] += 1
        elif self.violater == 1:
            players[self.player1].violater[1] += 1
        if self.error == 0:
            players[self.player0].error[0] += 1
        elif self.error == 1:
            players[self.player1].error[1] += 1
        if self.winner == 0:
            players[self.player0].win[0] += 1
            players[self.player1].lose[1] += 1
        elif self.winner == 1:
            players[self.player1].win[1] += 1
            players[self.player0].lose[0] += 1
        players[self.player0].updateWinRate()
        players[self.player1].updateWinRate()

    def valueAnalyse(self):
        import function
        import print_function

        def _sum(board):
            return sum(list(map((lambda k: 2 ** k[0] * (1 if k[1] else -1) * (1 if k[0] > 0 else 0)), board.board)))

        def _sum2(board):
            return sum(list(map((lambda k: 16 ** k[0] * (1 if k[1] else -1) * (1 if k[0] > 0 else 0)), board.board)))

        def tie(board):
            lst = list(map((lambda k: k[0] * (1 if k[1] else -1) * (1 if k[0] > 0 else 0)), board.board))
            lst.sort()
            while len(lst) > 1:
                if abs(lst[0]) > abs(lst[-1]):
                    return lst[0]
                if abs(lst[0]) < abs(lst[-1]):
                    return lst[-1]
                del lst[0], lst[-1]
            return 0

        def getSpace(board):
            return [len(board.getNone(True)), len(board.getNone(False))]

        sum_round = function.Function(name='sum_round', x_name='round', y_name='sum')
        sum2_round = function.Function(name='sum2_round', x_name='round', y_name='sum2')
        tie_round = function.Function(name='tie_round', x_name='round', y_name='tie')
        space_0_round = function.Function(name='space_{}_round'.format(self.player0), x_name='round', y_name='space_0_round')
        space_1_round = function.Function(name='space_{}_round'.format(self.player1), x_name='round', y_name='space_1_round')
        for currentRound in range(len(self.boards)):
            t = -1
            while self.boards[currentRound][t] is None:
                t -= 1
            lastBoard = self.boards[currentRound][t]
            sum_round.append((currentRound, _sum(lastBoard)))
            sum2_round.append((currentRound, _sum2(lastBoard)))
            tie_round.append((currentRound, tie(lastBoard)))
            space_0_round.append((currentRound, getSpace(lastBoard)[0]))
            space_1_round.append((currentRound, getSpace(lastBoard)[1]))
        print_function.printFunction_subplot(sum_round, tie_round, [space_0_round, space_1_round], marker='+')


def analyse(resultPath, encoding='utf-8-sig', plot=False):
    resultList = []
    players = {}
    for root, dirs, files in os.walk(resultPath):
        for file in files:
            if os.path.splitext(file)[-1] == '.txt' and file[0] != '_':
                print(os.path.join(root, file))
                result = MatchData(os.path.join(root, file), 'local', encoding)
                if plot and result.boards:
                    result.valueAnalyse()
                result.applyToPlayer(players)
                resultList.append(result)

    playersLst = list(players.values())
    playersLst.sort(key=lambda x: -x.overallWinRate)

    for player in playersLst:
        print(player.name, "先手胜率:", player.winRate[0], "后手胜率:", player.winRate[1])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('logs', type=Path, help='directory of local match logs')
    parser.add_argument('--encoding', default='utf-8-sig', help='input text encoding')
    parser.add_argument('--plot', action='store_true', help='display per-match plots with matplotlib')
    args = parser.parse_args()
    if not args.logs.is_dir():
        parser.error('logs must be an existing directory')
    analyse(args.logs, encoding=args.encoding, plot=args.plot)
