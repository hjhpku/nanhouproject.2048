# coding=utf-8
# 参赛队伍的AI要求:
#
# 须写在Player类里
#
# 须实现两个方法:
#
# __init__(self, isFirst, array):
#   -> 初始化
#   -> 参数: isFirst是否先手, 为bool变量, isFirst = True 表示先手
#   -> 参数: array随机序列, 为一个长度等于总回合数的list
#
# output(self, currentRound, board, mode):
#   -> 给出己方的决策(下棋的位置或合并的方向)
#   -> 参数: currentRound当前轮数, 为从0开始的int
#   -> 参数: board棋盘对象
#   -> 参数: mode模式, mode = 'position' 对应位置模式, mode = 'direction' 对应方向模式
#   -> 返回: 位置模式返回tuple (row, column), row行, 从上到下为0到3的int; column列, 从左到右为0到7的int
#   -> 返回: 方向模式返回direction = 0, 1, 2, 3 对应 上, 下, 左, 右
#
# 其余的属性与方法请自行设计

ROWS = 4  # 行总数
COLUMNS = 8  # 列总数
MAXLEVEL = 14  # 总级别数

# 棋子

from collections import namedtuple
import itertools
import time

'''
-> 初始化棋子
-> 参数: belong   归属, 为bool, True代表先手
-> 参数: position 位置, 为tuple
-> 参数: value    数值, 为int
'''

Chessman = namedtuple('Chessman', 'belong position value')


# 棋盘

class Chessboard:
    def __init__(self, array):
        '''
        -> 初始化棋盘
        '''
        self.array = array  # 随机序列
        self.board = {}  # 棋盘所有棋子
        self.belongs = {True: [], False: []}  # 双方的棋子位置
        self.decision = {True: (), False: ()}  # 双方上一步的决策
        self.time = {True: 0, False: 0}  # 双方剩余的时长
        self.anime = []  # 动画效果

    def add(self, belong, position, value=1):
        '''
        -> 在指定位置下棋
        '''
        self.decision[belong] = position
        belong = position[1] < COLUMNS // 2  # 重定义棋子的归属
        self.belongs[belong].append(position)
        self.board[position] = Chessman(belong, position, value)

    def move(self, belong, direction):
        '''
        -> 向指定方向合并, 返回是否变化
        '''
        self.anime = []
        self.decision[belong] = (direction,)

        def inBoard(position):  # 判断是否在棋盘内
            return position[0] in range(ROWS) and position[1] in range(COLUMNS)

        def isMine(position):  # 判断是否在领域中
            return belong if position[1] < COLUMNS // 2 else not belong

        def theNext(position):  # 返回下一个位置
            delta = [(-1, 0), (1, 0), (0, -1), (0, 1)][direction]
            return (position[0] + delta[0], position[1] + delta[1])

        def conditionalSorted(chessmanList):  # 返回根据不同的条件排序结果
            if direction == None: return []
            if direction == 0: return sorted(chessmanList, key=lambda x: x[0], reverse=False)
            if direction == 1: return sorted(chessmanList, key=lambda x: x[0], reverse=True)
            if direction == 2: return sorted(chessmanList, key=lambda x: x[1], reverse=False)
            if direction == 3: return sorted(chessmanList, key=lambda x: x[1], reverse=True)

        def move_one(chessman, eaten):  # 移动一个棋子并返回是否移动, eaten是已经被吃过的棋子位置
            nowPosition = chessman.position
            nextPosition = theNext(nowPosition)
            while inBoard(nextPosition) and isMine(nextPosition) and nextPosition not in self.board:  # 跳过己方空格
                nowPosition = nextPosition
                nextPosition = theNext(nextPosition)
            if inBoard(nextPosition) and nextPosition in self.board and nextPosition not in eaten \
                    and chessman.value == self.board[nextPosition].value:  # 满足吃棋条件
                self.anime.append(chessman.position + nextPosition)
                self.belongs[belong].remove(chessman.position)
                self.belongs[belong if nextPosition in self.belongs[belong] else not belong].remove(nextPosition)
                self.belongs[belong].append(nextPosition)
                self.board[nextPosition] = Chessman(belong, nextPosition, chessman.value + 1)
                del self.board[chessman.position]
                eaten.append(nextPosition)
                return True
            elif nowPosition != chessman.position:  # 不吃棋但移动了
                self.anime.append(chessman.position + nowPosition)
                self.belongs[belong].remove(chessman.position)
                self.belongs[belong].append(nowPosition)
                self.board[nowPosition] = Chessman(belong, nowPosition, chessman.value)
                del self.board[chessman.position]
                return True
            else:  # 未发生移动
                return False

        eaten = []
        change = False
        for _ in conditionalSorted(self.belongs[belong]):
            if move_one(self.board[_], eaten): change = True
        return change

    def getBelong(self, position):
        '''
        -> 返回归属
        '''
        return self.board[position].belong if position in self.board else position[1] < COLUMNS // 2

    def getValue(self, position):
        '''
        -> 返回数值
        '''
        return self.board[position].value if position in self.board else 0

    def getScore(self, belong):
        '''
        -> 返回某方的全部棋子数值列表
        '''
        return list(map(lambda x: self.board[x].value, self.belongs[belong]))

    def getNone(self, belong):
        '''
        -> 返回某方的全部空位列表
        '''
        return [(row, column) for row in range(ROWS) for column in range(COLUMNS) \
                if ((column < COLUMNS // 2) == belong) and (row, column) not in self.board]

    def getNext(self, belong, currentRound):
        '''
        -> 根据随机序列得到在本方领域允许下棋的位置
        '''
        available = self.getNone(belong)
        if not belong: available.reverse()  # 后手序列翻转
        return available[self.array[currentRound] % len(available)] if available != [] else ()

    def getDecision(self, belong):
        '''
        -> 返回上一步的决策信息
        -> 无决策为(), 位置决策为position, 方向决策为(direction,)
        -> 采用同类型返回值是为了和优化库统一接口
        '''
        return self.decision[belong]

    def updateTime(self, belong, time):
        '''
        -> 更新剩余时间
        '''
        self.time[belong] = time

    def getTime(self, belong):
        '''
        -> 返回剩余时间
        '''
        return self.time[belong]

    def getAnime(self):
        '''
        -> 返回动画效果辅助信息
        '''
        return self.anime

    def copy(self):
        '''
        -> 返回一个对象拷贝
        '''
        new = Chessboard(self.array)
        new.board = self.board.copy()
        new.belongs[True] = self.belongs[True].copy()
        new.belongs[False] = self.belongs[False].copy()
        new.decision = self.decision.copy()
        new.time = self.time.copy()
        new.anime = self.anime.copy()
        return new

    def __repr__(self):
        '''
        -> 打印棋盘, + 代表先手, - 代表后手
        '''
        return '\n'.join(
            [' '.join([('+' if self.getBelong((row, column)) else '-') + str(self.getValue((row, column))).zfill(2) \
                       for column in range(COLUMNS)]) \
             for row in range(ROWS)])

    __str__ = __repr__


# 我们使用的Chessboard
class MyChessboard:
    def __init__(self, board):
        """
        -> 初始化棋盘
        """
        self.array = board.array  # 随机序列
        if isinstance(board, MyChessboard):
            self.board = board.board[:]
        else:
            self.board = [(board.getValue((y, x)), board.getBelong((y, x))) for y in range(ROWS) for x in
                          range(COLUMNS)]  # 棋盘所有棋子

    def add(self, belong, position, value=1):
        """
        -> 在指定位置下棋
        """
        belong = position[1] < COLUMNS // 2  # 重定义棋子的归属
        self.board[position[1] + position[0] * COLUMNS] = (value, belong)

    def move(self, belong, direction):
        """
        -> 向指定方向合并, 返回是否变化
        """

        def move_one(y, x, eaten):  # 移动单个子
            if not self.board[x + y * COLUMNS][0] or self.board[x + y * COLUMNS][1] != belong:  # 空格或非我方棋子
                return False
            bias = [(-1, 0), (1, 0), (0, -1), (0, 1)]  # 不同方向的偏移量
            y_, x_ = y, x
            next_y, next_x = y_ + bias[direction][0], x_ + bias[direction][1]
            while 0 <= next_y < ROWS and 0 <= next_x < COLUMNS and \
                    not self.board[next_x + next_y * COLUMNS][0] and \
                    belong == self.board[next_x + next_y * COLUMNS][1]:  # 是我方空格
                y_, x_ = next_y, next_x
                next_y, next_x = y_ + bias[direction][0], x_ + bias[direction][1]
            if 0 <= next_y < ROWS and 0 <= next_x < COLUMNS and \
                    self.board[x + y * COLUMNS][0] == self.board[next_x + next_y * COLUMNS][0] and (
                    next_x, next_y) not in eaten:  # 满足吃棋条件
                eaten.add((next_x, next_y))
                # 清空原来的位置
                self.board[x + y * COLUMNS] = (0, x < COLUMNS // 2)
                # 合并新的子
                self.board[next_x + next_y * COLUMNS] = (self.board[next_x + next_y * COLUMNS][0] + 1, belong)
                return True
            elif y_ != y or x_ != x:  # 不吃棋但移动了
                value = self.board[x + y * COLUMNS][0]
                # 清空原来的位置
                self.board[x + y * COLUMNS] = (0, x < COLUMNS // 2)
                # 占领新的的位置
                self.board[x_ + y_ * COLUMNS] = (value, belong)
                return True
            else:  # 没有移动
                return False

        eaten = set()
        change = False
        if direction == 0:
            for x in range(COLUMNS):
                for y in range(ROWS):
                    if move_one(y, x, eaten): change = True
        elif direction == 1:
            for x in range(COLUMNS):
                for y in range(ROWS - 1, -1, -1):
                    if move_one(y, x, eaten): change = True
        elif direction == 2:
            for y in range(ROWS):
                for x in range(COLUMNS):
                    if move_one(y, x, eaten): change = True
        elif direction == 3:
            for y in range(ROWS):
                for x in range(COLUMNS - 1, -1, -1):
                    if move_one(y, x, eaten): change = True

        return change

    def getBelong(self, position):
        """
        -> 返回归属
        """
        return self.board[position[1] + position[0] * COLUMNS][1]

    def getValue(self, position):
        """
        -> 返回数值
        """
        return self.board[position[1] + position[0] * COLUMNS][0]

    def getNone(self, belong):
        """
        -> 返回某方的全部空位列表
        """
        return [(row, column) for row in range(ROWS) for column in range(COLUMNS) \
                if ((column < COLUMNS // 2) == belong) and self.board[column + row * COLUMNS][0] == 0]

    def getNext(self, belong, currentRound):
        """
        -> 根据随机序列得到在本方领域允许下棋的位置
        """
        available = self.getNone(belong)
        if not belong: available.reverse()  # 后手序列翻转
        return available[self.array[currentRound] % len(available)] if available != [] else ()

    def copy(self):
        """
        -> 返回一个对象拷贝
        """
        new = MyChessboard(self)
        return new

    def __repr__(self):
        """
        -> 打印棋盘, + 代表先手, - 代表后手
        """
        string = ''
        for t in range(ROWS * COLUMNS):
            string += ('+' if self.board[t][1] else '-') + str(self.board[t][0]).zfill(2) + ' '
            if (t + 1) % COLUMNS == 0:
                string += '\n'
        return string

    __str__ = __repr__


class Player:
    class DecisionTreeNode:
        """

        :param board: 当前棋局
        :param depth: 决策树深度,depth % 4 == 0,1,2,3表示先手下棋，后手下棋，先手移动，后手移动
        :param prevoperation:
        """

        def __init__(self, board, depth, isFirst, parent=None):
            self.board = board
            self.depth = depth
            self.isFirst = isFirst
            self.currentRound = depth // 4
            self.currentPlayer = False if depth % 2 else True
            self.isCurrent = isFirst == self.currentPlayer
            self.mode = (depth % 4) // 2
            self.parent = parent
            self.value = 0
            self.children = dict()
            self.bestOperation = None

        def search(self, maxDepth, time, abLimit=None):
            if self.depth == maxDepth:
                self.value = self.evaluate(time)
                return

            newAbLimit = None

            if self.mode == 0:  # 下棋
                posList = [self.board.getNext(self.currentPlayer, self.currentRound)] if self.board.getNext(
                    self.currentPlayer, self.currentRound) != () else (
                    [self.board.getNone(not self.currentPlayer)[0]] if self.board.getNone(
                        not self.currentPlayer) else [])
                for pos in posList:  # 对方下棋位置
                    if pos in self.children:
                        self.children[pos].search(maxDepth, time, newAbLimit)
                        newNode = self.children[pos]
                    else:
                        newBoard = self.board.copy()
                        newBoard.add(self.currentPlayer, pos)
                        newNode = Player.DecisionTreeNode(newBoard, self.depth + 1, self.isFirst, self)
                        newNode.search(maxDepth, time, newAbLimit)
                        self.children[pos] = newNode

                    if newAbLimit is None:
                        newAbLimit = newNode.value
                        self.value = newAbLimit
                        self.bestOperation = pos
                    else:
                        if (self.isCurrent and newNode.value > self.value) or (
                                not self.isCurrent and newNode.value < self.value):
                            self.value = newAbLimit = newNode.value
                            self.bestOperation = pos
                    if abLimit is not None and ((self.isCurrent and newNode.value >= abLimit) or
                                                (not self.isCurrent and newNode.value <= abLimit)):
                        break

            else:
                for direction in ((3, 2, 1, 0) if self.currentPlayer else (2, 3, 0, 1)):
                    if direction in self.children:
                        self.children[direction].search(maxDepth, time, newAbLimit)
                        newNode = self.children[direction]
                    else:
                        newBoard = self.board.copy()
                        if not newBoard.move(self.currentPlayer, direction):
                            continue
                        newNode = Player.DecisionTreeNode(newBoard, self.depth + 1, self.isFirst, self)
                        newNode.search(maxDepth, time, newAbLimit)
                        self.children[direction] = newNode

                    if newAbLimit is None:
                        newAbLimit = newNode.value
                        self.value = newAbLimit
                        self.bestOperation = direction
                    else:
                        if (self.isCurrent and newNode.value > self.value) or \
                                (not self.isCurrent and newNode.value < self.value):
                            self.value = newAbLimit = newNode.value
                            self.bestOperation = direction
                    if abLimit is not None and ((self.isCurrent and newNode.value >= abLimit) or
                                                (not self.isCurrent and newNode.value <= abLimit)):
                        break
            if not self.children:
                newBoard = self.board.copy()
                newNode = Player.DecisionTreeNode(newBoard, self.depth + 1, self.isFirst, self)
                newNode.search(maxDepth, time)
                self.children[None] = newNode
                self.value = newNode.value
                self.bestOperation = None

        def evaluate(self, time):
            if time > 1:
                value = 0
                for y in range(ROWS):
                    for x in range(COLUMNS):
                        chessValue = self.board.getValue((y, x))
                        isMyChess = (self.board.getBelong((y, x)) == self.isFirst)
                        isBottomSide = (x < 3) if self.isFirst else (x > 4)
                        valuePlus = (1 if isMyChess else -1) \
                                    * (2.5 ** chessValue if chessValue != 0 else 0)
                        if (chessValue > 4) and isMyChess and isBottomSide:
                            valuePlus *= 1.2
                        value += valuePlus
                return value
            elif time > 0.5:
                value = 0
                for y in range(ROWS):
                    for x in range(COLUMNS):
                        chessValue = self.board.getValue((y, x))
                        isMyChess = (self.board.getBelong((y, x)) == self.isFirst)
                        isBottomSide = (x < 2) if self.isFirst else (x > 5)
                        valuePlus = (1 if isMyChess else -1) \
                                    * (4 ** chessValue if chessValue != 0 else 0)
                        if (chessValue > 4) and isMyChess and isBottomSide:
                            valuePlus *= 1.2
                        value += valuePlus
                return value
            else:
                value = 0
                for y in range(4):
                    for x in range(8):
                        chessValue = self.board.getValue((y, x))
                        isMyChess = (self.board.getBelong((y, x)) == self.isFirst)
                        isBottomSide = (x < 1) if self.isFirst else (x > 6)
                        valuePlus = (1 if isMyChess else -1) \
                                    * (4 ** chessValue if chessValue != 0 else 0)
                        if (chessValue > 4) and isMyChess and isBottomSide:
                            valuePlus *= 1.4
                        value += valuePlus
                return value

        def inorderTree(self):
            ret = [(self.bestOperation, self.value)]
            for child in self.children:
                ret.append(child)
                ret.append(self.children[child].inorderTree())
            return ret

        def __str__(self):
            return str(self.inorderTree())

        __repr__ = __str__

    class DecisionTree:
        def __init__(self, isFirst, array):
            nullBoard = MyChessboard(Chessboard(array))
            self.maxDepth = 4 * len(array)
            self.root = Player.DecisionTreeNode(nullBoard, 0, isFirst)
            self.currentDepth = 0

        def search(self, depth, time):
            self.root.search(min(self.root.depth + depth, self.maxDepth), time)

        def applyOperation(self, operation, currentBoard):
            if operation in self.root.children:
                self.root = self.root.children[operation]
                self.root.parent = None
            else:  # "没听说过的"决策
                self.root = Player.DecisionTreeNode(MyChessboard(currentBoard), self.root.depth + 1, self.root.isFirst)

        def getbestOperation(self):
            return self.root.bestOperation

    def __init__(self, isFirst, array):
        # 初始化

        self.isFirst = isFirst
        self.array = array
        self.decisionTree = self.DecisionTree(self.isFirst, array)
        self.maxDepth = 6
        self.systemTime = 10
        self.decisionTree.search(self.maxDepth, self.systemTime)

        depStrList = ([4, 4, 4, 6, 4, 6, 4, 4, 4, 6]) + ([4, 6, 4, 4, 6, 6, 4, 6, 4, 6]) * 3
        self.depthStrategy = depStrList

    def output(self, currentRound, board, mode):
        if currentRound % 5 == 0:
            if currentRound < 200:
                self.maxDepth = self.depthStrategy[currentRound // 5]
            else:
                self.maxDepth = 6
                # 防止超时
                self.systemTime = board.getTime(self.isFirst)
                if self.systemTime < 1:
                    self.maxDepth = 4
                if self.systemTime < 0.5:
                    self.maxDepth = 2
        self.maxDepth = 6
        if currentRound == 0 and mode == 'position' and self.isFirst:
            pass
        else:
            # 更新对方操作
            lastoperation = board.getDecision(not self.isFirst)
            lastoperation = None if lastoperation == () else (
                lastoperation[0] if len(lastoperation) == 1 else lastoperation)
            self.decisionTree.applyOperation(lastoperation, board)

        if mode[0] == '_':
            # 无可用操作
            self.decisionTree.applyOperation(None, board)
            return None
        # 暴搜
        self.decisionTree.search(self.maxDepth, self.systemTime)
        bestOperation = self.decisionTree.getbestOperation()
        self.decisionTree.applyOperation(bestOperation, board)
        return bestOperation


def test1(board):
    board.add(True, (0, 0), 1)
    board.add(True, (1, 0), 2)
    board.add(True, (2, 0), 3)
    board.add(True, (3, 0), 4)
    board.add(True, (0, 1), 5)
    board.add(True, (1, 1), 6)
    board.add(True, (2, 1), 7)
    board.add(True, (3, 1), 8)

    it = itertools.repeat(None, 50000)
    beginTime = time.perf_counter()
    for _ in it:
        board.move(True, 3)
        board.move(True, 2)
    endTime = time.perf_counter()
    print("1:", endTime - beginTime)


def test2(board):
    board.add(True, (0, 0), 1)
    board.add(True, (1, 0), 2)
    board.add(True, (2, 0), 3)
    board.add(True, (3, 0), 4)
    board.add(True, (0, 1), 5)
    board.add(True, (1, 1), 6)
    board.add(True, (2, 1), 7)
    board.add(True, (3, 1), 8)

    it = itertools.repeat(None, 100000)
    beginTime = time.perf_counter()
    for _ in it:
        new = board.copy()
    endTime = time.perf_counter()
    print("2:", endTime - beginTime)


def test3(board):
    board.add(True, (0, 0), 1)
    board.add(True, (1, 0), 2)
    board.add(True, (2, 0), 3)
    board.add(True, (3, 0), 4)
    board.add(True, (0, 1), 5)
    board.add(True, (1, 1), 6)
    board.add(True, (2, 1), 7)
    board.add(True, (3, 1), 8)

    it = itertools.repeat(None, 100000)
    beginTime = time.perf_counter()
    for _ in it:
        a = board.getScore(True)
    endTime = time.perf_counter()
    print("3:", endTime - beginTime)


def test4(board):
    board.add(True, (2, 2), 1)
    board.add(True, (1, 1), 2)
    board.add(True, (2, 6), 7)
    board.add(True, (1, 5), 5)
    player = Player(True, [i ** 2 for i in range(100)])
    player.decisionTree.root.board = board
    it = itertools.repeat(None, 1000)
    beginTime = time.perf_counter()
    for _ in it:
        player = Player(True, [i ** 2 for i in range(100)])
        player.decisionTree.root.board = board
        player.decisionTree.search(6, 10)
    endTime = time.perf_counter()
    print(endTime - beginTime)
    beginTime = time.perf_counter()
    for _ in it:
        player = Player(True, [i ** 2 for i in range(100)])
        player.decisionTree.root.board = board
    endTime = time.perf_counter()
    print("4:", endTime - beginTime)


def test(board):
    test1(board.copy())
    test2(board.copy())
    # test3(board.copy())
    test4(board.copy())
    print("-------------------------------")


if __name__ == '__main__':
    test(Chessboard([i for i in range(10000)]))
    test(MyChessboard(Chessboard([i for i in range(10000)])))
