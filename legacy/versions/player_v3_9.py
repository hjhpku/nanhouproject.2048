# coding=utf-8
# 更新：重写了对立判断，一旦发生对立强制堵塞
# 实现了alpha-beta剪枝、更高效的MyChessboard棋盘类、优化的价值函数、启发式向对方落子或防止对方在己方落子的策略
# 此版本价值函数是“激进的”
# TODO：优化价值函数，增强后期尤其是劣势下合并大子的能力（重要）
# TODO：优化搜索策略，包括剪枝、启发式
# TODO：学习并应用新的搜索策略，如蒙特卡洛算法
# TODO：优化的向对方下子策略
# TODO：优化整体效率
# TODO：设计自动对战以及大数据分析系统，以用于启发式搜索和参数调整
# TODO：持续关注竞技场选手，考虑抓取有价值的对局进行研究
import random
import itertools
import time

MAXTIME = 5     # 最大时间限制
ROUNDS = 500    # 总回合数
REPEAT = 10     # 单循环轮数

ROWS = 4        # 行总数
COLUMNS = 8     # 列总数
MAXLEVEL = 14   # 总级别数

SLEEP = 0.3       # 直播等待时间

ARRAY = list(range(ROUNDS))  # 随机(?)列表

NAMES = {_: str(2 ** _).zfill(4) for _ in range(MAXLEVEL)}  # 将内在级别转换为显示对象的字典
NAMES[0] = '0000'

DIRECTIONS = {0: 'up', 1: 'down', 2: 'left', 3: 'right', None: 'None'}    # 换算方向的字典
PLAYERS = {True: 'player 0', False: 'player 1'}  # 换算先后手名称的字典

PICTURES = ['nanami', 'ayase']  # 游戏图片名称
LENGTH = 100                    # 格子的边长
PADX = PADY = 10                # 边界填充的距离
WORD_SIZE = (5, 2)              # 标签大小
FONT = ('Verdana', 40, 'bold')  # 文字字体

COLOR_BACKGROUND = '#92877d'    # 全局背景色
COLOR_NONE = '#9e948a'          # 初始界面方格色

COLOR_CELL = {'+': '#eee4da', '-': '#f2b179'}  # 双方的方格色
COLOR_WORD = {'+': '#776e65', '-': '#f9f6f2'}  # 双方的文字色

KEY_BACKWARD = "\'[\'"  # 回退
KEY_FORWARD = "\']\'"   # 前进


# 棋子

from collections import namedtuple


# 内置的棋盘类，只用于初始化MyChessboard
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


    def add(self, belong, position, value = 1):
        '''
        -> 在指定位置下棋
        '''
        self.decision[belong] = position
        belong = position[1] < COLUMNS // 2  # 重定义棋子的归属
        self.belongs[belong].append(position)
        self.board[position] = Chessman(belong, position, value)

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
        return '\n'.join([' '.join([('+' if self.getBelong((row, column)) else '-') + str(self.getValue((row, column))).zfill(2) \
                                   for column in range(COLUMNS)]) \
                         for row in range(ROWS)])
    __str__ = __repr__


# 我们使用的Chessboard，用于在内部模拟棋盘变化
# TODO：进一步优化棋盘模拟效率（效益较低）
class MyChessboard:
    def __init__(self, board, array=None):
        """
        -> 初始化棋盘
        """

        if array is not None or board is None:
            self.array = array
            self.board = []
            for _ in range(4):
                self.board += [(0, True) for i in range(4)]
                self.board += [(0, False) for i in range(4)]
            return
        elif board is not None:
            self.array = board.array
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

    # XZH的旧版move
    def _move(self, belong, direction):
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
    
    # CYB的新版move
    def move(self, belong, direction):
        """
        -> 向指定方向合并, 返回是否变化
        0, 1, 2, 3 分别代指 上, 下, 左, 右
        每个self.board上的 (8y+x) 格都是 (log_2 绝对Value, belong) 的tuple
        
        """
        
        change = False  # 返回是否变化
        
        if belong:  # 先手移动
            if direction == 0:  # 向上移动
                
                
                for x in range(4):  # 枚举先手的列
                    tempValue, tempY = -1, -8  # 设置临时固定格
                    for eightY in range(0, 32, 8):  # 从上至下枚举先手的行
                        pieceValue, pieceBelong = self.board[eightY + x]  # 读取扫描格
                        if pieceValue != 0:  # 如果扫描棋子非零
                            if pieceBelong:  # 如果扫描棋子是先手方
                                if pieceValue == tempValue:  # 如果扫描棋子能吃掉固定棋子
                                    self.board[tempY + x] = (tempValue + 1, True)  # 吃
                                    change = True  # 产生了修改
                                    tempValue = -1  # 重置临时固定棋子数值
                                else:  # 如果扫描棋子不能吃掉固定棋子
                                    tempY += 8  # 固定格上移
                                    self.board[tempY + x] = (pieceValue, True)  # 移
                                    tempValue = pieceValue  # 改变固定棋子数值
                                    if tempY != eightY:  # 如果真的发生了移动
                                        change = True  # 产生了修改
                            else:  # 如果扫描格为后手方
                                for _ in range(tempY + 8, eightY, 8):  # 填充固定格到扫描格之间的位置
                                    self.board[_ + x] = (0, True)  # 填
                                tempValue = pieceValue  # 更新固定格数值
                                tempY = eightY  # 更新固定格位置
                    if tempY != -8:  # 如果不是一列空的
                        for _ in range(tempY + 8, 32, 8):  # 填充固定格到棋盘边缘
                            self.board[_ + x] = (0, True)  # 填
                
                for x in range(4, 8):  # 枚举后手的列
                    lastValue = -1  # 设置临时固定格
                    for eightY in range(0, 32, 8):  # 从上至下枚举后手的行
                        pieceValue, pieceBelong = self.board[eightY + x]  # 读取扫描格
                        if pieceBelong and lastValue == pieceValue:  # 如果扫描格为我方且可吃
                            self.board[eightY + x] = (0, False)  # 扫描格变空
                            self.board[eightY - 8 + x] = (pieceValue + 1, True)  # 固定格
                            pieceValue = -1  # 间接重置固定格数值
                            change = True
                        lastValue = pieceValue  # 更新固定格数值
                        
                
            elif direction == 1:  # 向下移动
                
                
                for x in range(4):  # 枚举先手的列
                    tempValue, tempY = -1, 32  # 设置临时固定格
                    for eightY in range(24, -8, -8):  # 从下至上枚举先手的行
                        pieceValue, pieceBelong = self.board[eightY + x]  # 读取扫描格
                        if pieceValue != 0:  # 如果扫描棋子非零
                            if pieceBelong:  # 如果扫描棋子是先手方
                                if pieceValue == tempValue:  # 如果扫描棋子能吃掉固定棋子
                                    self.board[tempY + x] = (tempValue + 1, True)  # 吃
                                    change = True  # 产生了修改
                                    tempValue = -1  # 重置临时固定棋子数值
                                else:  # 如果扫描棋子不能吃掉固定棋子
                                    tempY -= 8  # 固定格下移
                                    self.board[tempY + x] = (pieceValue, True)  # 移
                                    tempValue = pieceValue  # 改变固定棋子数值
                                    if tempY != eightY:  # 如果真的发生了移动
                                        change = True  # 产生了修改
                            else:  # 如果扫描格为后手方
                                for _ in range(tempY - 8, eightY, -8):  # 填充固定格到扫描格之间的位置
                                    self.board[_ + x] = (0, True)  # 填
                                tempValue = pieceValue  # 更新固定格数值
                                tempY = eightY  # 更新固定格位置
                    if tempY != 32:  # 如果不是一列空的
                        for _ in range(tempY - 8, -8, -8):  # 填充固定格到棋盘边缘
                            self.board[_ + x] = (0, True)  # 填
                        
                for x in range(4, 8):  # 枚举后手的列
                    lastValue = -1  # 设置临时固定格
                    for eightY in range(24, -8, -8):  # 从下至上枚举后手的行
                        pieceValue, pieceBelong = self.board[eightY + x]  # 读取扫描格
                        if pieceBelong and lastValue == pieceValue:  # 如果扫描格为我方且可吃
                            self.board[eightY + x] = (0, False)  # 扫描格变空
                            self.board[eightY + 8 + x] = (pieceValue + 1, True)  # 固定格
                            pieceValue = -1  # 间接重置固定格数值
                            change = True
                        lastValue = pieceValue  # 更新固定格数值
                        
                
            elif direction == 2:  # 向左移动, 采用新的
                
                
                for eightY in range(0, 32, 8):  # 枚举行
                    tempValue, tempX = -1, -1  # 设置临时固定格
                    if self.board[eightY + 4][1]:
                        upBound = 5
                    else:
                        upBound = 4
                    for x in range(upBound):  # 从左至右枚举先手的列
                        pieceValue, pieceBelong = self.board[eightY + x]  # 读取扫描格
                        if pieceValue != 0:  # 如果扫描棋子非零
                            if pieceBelong:  # 如果扫描棋子是先手方
                                if pieceValue == tempValue:  # 如果扫描棋子能吃掉固定棋子
                                    self.board[eightY + tempX] = (tempValue + 1, True)  # 吃
                                    change = True  # 产生了修改
                                    tempValue = -1  # 重置临时固定棋子数值
                                else:  # 如果扫描棋子不能吃掉固定棋子
                                    tempX += 1  # 固定格上移
                                    self.board[eightY + tempX] = (pieceValue, True)  # 移
                                    tempValue = pieceValue  # 改变固定棋子数值
                                    if tempX != x:  # 如果真的发生了移动
                                        change = True  # 产生了修改
                            else:  # 如果扫描格为后手方
                                for _ in range(tempX + 1, x):  # 填充固定格到扫描格之间的位置
                                    self.board[eightY + _] = (0, True)  # 填
                                tempValue = pieceValue  # 更新固定格数值
                                tempX = x  # 更新固定格位置
                    if tempX != -1:  # 如果不是一列空的
                        for _ in range(tempX + 1, 4):  # 填充固定格到棋盘边缘
                            self.board[eightY + _] = (0, True)  # 填
                        if tempX < 4 and upBound == 5:  # 第五格退出先手棋子后属于对方
                            self.board[eightY + 4] = (0, False)  # 填
                    lastValue = -1  # 设置临时固定格
                    for xPlus in range(eightY + 4, eightY + 8):  # 枚举后手的列
                        pieceValue, pieceBelong = self.board[xPlus]  # 读取扫描格
                        if pieceBelong and lastValue == pieceValue:  # 如果扫描格为我方且可吃
                            self.board[xPlus] = (0, False)  # 扫描格变空
                            self.board[xPlus - 1] = (pieceValue + 1, True)  # 固定格
                            pieceValue = -1  # 间接重置固定格数值
                            change = True
                        lastValue = pieceValue  # 更新固定格数值
                        
                
            elif direction == 3:  # 向右移动
                
                
                for eightY in range(0, 32, 8):  # 枚举行
                    lastValue = -1  # 设置临时固定格
                    for xPlus in range(eightY + 7, eightY + 3, -1):  # 枚举后手的列
                        pieceValue, pieceBelong = self.board[xPlus]  # 读取扫描格
                        if pieceBelong and lastValue == pieceValue:  # 如果扫描格为我方且可吃
                            self.board[xPlus] = (0, False)  # 扫描格变空
                            self.board[xPlus + 1] = (pieceValue + 1, True)  # 固定格
                            pieceValue = -1  # 间接重置固定格数值
                            change = True
                        lastValue = pieceValue  # 更新固定格数值
                    
                    tempValue, tempX = self.board[eightY + 4][0], 4  # 设置临时固定格
                    if tempValue == 0:
                        tempValue = -1
                    for x in range(3, -1, -1):  # 从右至左枚举先手的列
                        pieceValue, pieceBelong = self.board[eightY + x]  # 读取扫描格
                        if pieceValue != 0:  # 如果扫描棋子非零
                            if pieceBelong:  # 如果扫描棋子是先手方
                                if pieceValue == tempValue:  # 如果扫描棋子能吃掉固定棋子
                                    self.board[eightY + tempX] = (tempValue + 1, True)  # 吃
                                    change = True  # 产生了修改
                                    tempValue = -2  # 重置临时固定棋子数值
                                else:  # 如果扫描棋子不能吃掉固定棋子
                                    tempX -= 1  # 固定格左移
                                    self.board[eightY + tempX] = (pieceValue, True)  # 移
                                    tempValue = pieceValue  # 改变固定棋子数值
                                    if tempX != x:  # 如果真的发生了移动
                                        change = True  # 产生了修改
                            else:  # 如果扫描格为后手方
                                for _ in range(eightY + x + 1, eightY + tempX):  # 填充固定格到扫描格之间的位置
                                    self.board[_] = (0, True)  # 填
                                tempValue = pieceValue  # 更新固定格数值
                                tempX = x  # 更新固定格位置
                    if not(tempX == 4 and tempValue == -1):  # 如果不是一列空的
                        for _ in range(eightY, eightY + tempX):  # 填充固定格到棋盘边缘
                            self.board[_] = (0, True)  # 填
                        
                
        else:  # 后手移动
            if direction == 0:  # 向上移动
                
                
                for x in range(4, 8):  # 枚举后手的列
                    tempValue, tempY = -1, -8  # 设置临时固定格
                    for eightY in range(0, 32, 8):  # 从上至下枚举后手的行
                        pieceValue, pieceBelong = self.board[eightY + x]  # 读取扫描格
                        if pieceValue != 0:  # 如果扫描棋子非零
                            if pieceBelong:  # 如果扫描棋子是先手方
                                for _ in range(tempY + 8, eightY, 8):  # 填充固定格到扫描格之间的位置
                                    self.board[_ + x] = (0, False)  # 填
                                tempValue = pieceValue  # 更新固定格数值
                                tempY = eightY  # 更新固定格位置
                            else:  # 如果扫描格为后手方
                                if pieceValue == tempValue:  # 如果扫描棋子能吃掉固定棋子
                                    self.board[tempY + x] = (tempValue + 1, False)  # 吃
                                    change = True  # 产生了修改
                                    tempValue = -1  # 重置临时固定棋子数值
                                else:  # 如果扫描棋子不能吃掉固定棋子
                                    tempY += 8  # 固定格上移
                                    self.board[tempY + x] = (pieceValue, False)  # 移
                                    tempValue = pieceValue  # 改变固定棋子数值
                                    if tempY != eightY:  # 如果真的发生了移动
                                        change = True  # 产生了修改
                    if tempY != -8:  # 如果不是一列空的
                        for _ in range(tempY + 8, 32, 8):  # 填充固定格到棋盘边缘
                            self.board[_ + x] = (0, False)  # 填
                        
                for x in range(4):  # 枚举先手的列
                    lastValue = -1  # 设置临时固定格
                    for eightY in range(0, 32, 8):  # 从上至下枚举先手的行
                        pieceValue, pieceBelong = self.board[eightY + x]  # 读取扫描格
                        if (not pieceBelong) and lastValue == pieceValue:  # 如果扫描格为后手方且可吃
                            self.board[eightY + x] = (0, True)  # 扫描格变空
                            self.board[eightY - 8 + x] = (pieceValue + 1, False)  # 固定格
                            pieceValue = -1  # 间接重置固定格数值
                            change = True
                        lastValue = pieceValue  # 更新固定格数值
                        
                
            elif direction == 1:  # 向下移动
                
                
                for x in range(4, 8):  # 枚举后手的列
                    tempValue, tempY = -1, 32  # 设置临时固定格
                    for eightY in range(24, -8, -8):  # 从下至上枚举后手的行
                        pieceValue, pieceBelong = self.board[eightY + x]  # 读取扫描格
                        if pieceValue != 0:  # 如果扫描棋子非零
                            if pieceBelong:  # 如果扫描棋子是先手方
                                for _ in range(tempY - 8, eightY, -8):  # 填充固定格到扫描格之间的位置
                                    self.board[_ + x] = (0, False)  # 填
                                tempValue = pieceValue  # 更新固定格数值
                                tempY = eightY  # 更新固定格位置
                            else:  # 如果扫描格为后手方
                                if pieceValue == tempValue:  # 如果扫描棋子能吃掉固定棋子
                                    self.board[tempY + x] = (tempValue + 1, False)  # 吃
                                    change = True  # 产生了修改
                                    tempValue = -1  # 重置临时固定棋子数值
                                else:  # 如果扫描棋子不能吃掉固定棋子
                                    tempY -= 8  # 固定格下移
                                    self.board[tempY + x] = (pieceValue, False)  # 移
                                    tempValue = pieceValue  # 改变固定棋子数值
                                    if tempY != eightY:  # 如果真的发生了移动
                                        change = True  # 产生了修改
                    if tempY != 32:  # 如果不是一列空的
                        for _ in range(tempY - 8, -8, -8):  # 填充固定格到棋盘边缘
                            self.board[_ + x] = (0, False)  # 填
                        
                for x in range(4):  # 枚举先手的列
                    lastValue = -1  # 设置临时固定格
                    for eightY in range(24, -8, -8):  # 从下至上枚举先手的行
                        pieceValue, pieceBelong = self.board[eightY + x]  # 读取扫描格
                        if (not pieceBelong) and lastValue == pieceValue:  # 如果扫描格为我方且可吃
                            self.board[eightY + x] = (0, True)  # 扫描格变空
                            self.board[eightY + 8 + x] = (pieceValue + 1, False)  # 固定格
                            pieceValue = -1  # 间接重置固定格数值
                            change = True
                        lastValue = pieceValue  # 更新固定格数值
                        
                
            elif direction == 2:  # 向左移动
                
                
                for eightY in range(0, 32, 8):  # 枚举行
                    lastValue = -1  # 设置临时固定格
                    for xPlus in range(eightY, eightY + 4):  # 枚举后手的列
                        pieceValue, pieceBelong = self.board[xPlus]  # 读取扫描格
                        if (not pieceBelong) and lastValue == pieceValue:  # 如果扫描格为我方且可吃
                            self.board[xPlus] = (0, True)  # 扫描格变空
                            self.board[xPlus - 1] = (pieceValue + 1, False)  # 固定格
                            pieceValue = -1  # 间接重置固定格数值
                            change = True
                        lastValue = pieceValue  # 更新固定格数值
                        
                    tempValue, tempX = self.board[eightY + 3][0], 3  # 设置临时固定格
                    if tempValue == 0:
                        tempValue = -1
                    for x in range(4, 8):  # 从左至右枚举先手的列
                        pieceValue, pieceBelong = self.board[eightY + x]  # 读取扫描格
                        if pieceValue != 0:  # 如果扫描棋子非零
                            if pieceBelong:  # 如果扫描棋子是先手方
                                for _ in range(eightY + tempX + 1, eightY + x):  # 填充固定格到扫描格之间的位置
                                    self.board[_] = (0, False)  # 填
                                tempValue = pieceValue  # 更新固定格数值
                                tempX = x  # 更新固定格位置
                            else:  # 如果扫描格为后手方
                                if pieceValue == tempValue:  # 如果扫描棋子能吃掉固定棋子
                                    self.board[eightY + tempX] = (tempValue + 1, False)  # 吃
                                    change = True  # 产生了修改
                                    tempValue = -2  # 重置临时固定棋子数值
                                else:  # 如果扫描棋子不能吃掉固定棋子
                                    tempX += 1  # 固定格左移
                                    self.board[eightY + tempX] = (pieceValue, False)  # 移
                                    tempValue = pieceValue  # 改变固定棋子数值
                                    if tempX != x:  # 如果真的发生了移动
                                        change = True  # 产生了修改
                    if not(tempX == 3 and tempValue == -1):  # 如果不是一列空的
                        for _ in range(eightY + tempX + 1, eightY + 8):  # 填充固定格到棋盘边缘
                            self.board[_] = (0, False)  # 填
                        
                
            elif direction == 3:  # 向右移动
                
                
                for eightY in range(0, 32, 8):  # 枚举行
                    tempValue, tempX = -1, 8  # 设置临时固定格
                    if self.board[eightY + 3][1]:
                        upBound = 3
                    else:
                        upBound = 2
                    for x in range(7, upBound, -1):  # 从左至右枚举先手的列
                        pieceValue, pieceBelong = self.board[eightY + x]  # 读取扫描格
                        if pieceValue != 0:  # 如果扫描棋子非零
                            if pieceBelong:  # 如果扫描棋子是先手方
                                for _ in range(eightY + x + 1, eightY + tempX):  # 填充固定格到扫描格之间的位置
                                    self.board[_] = (0, False)  # 填
                                tempValue = pieceValue  # 更新固定格数值
                                tempX = x  # 更新固定格位置
                            else:  # 如果扫描格为后手方
                                if pieceValue == tempValue:  # 如果扫描棋子能吃掉固定棋子
                                    self.board[eightY + tempX] = (tempValue + 1, False)  # 吃
                                    change = True  # 产生了修改
                                    tempValue = -1  # 重置临时固定棋子数值
                                else:  # 如果扫描棋子不能吃掉固定棋子
                                    tempX -= 1  # 固定格左移
                                    self.board[eightY + tempX] = (pieceValue, False)  # 移
                                    tempValue = pieceValue  # 改变固定棋子数值
                                    if tempX != x:  # 如果真的发生了移动
                                        change = True  # 产生了修改
                    if tempX != 8:  # 如果不是一列空的
                        for _ in range(4, tempX):  # 填充固定格到棋盘边缘
                            self.board[eightY + _] = (0, False)  # 填
                        if tempX > 3 and upBound == 2:  # 第三格退出先手棋子后属于对方
                            self.board[eightY + 3] = (0, True)  # 填
                    lastValue = -1  # 设置临时固定格
                    for xPlus in range(eightY + 3, eightY - 1, -1):  # 枚举后手的列
                        pieceValue, pieceBelong = self.board[xPlus]  # 读取扫描格
                        if (not pieceBelong) and lastValue == pieceValue:  # 如果扫描格为我方且可吃
                            self.board[xPlus] = (0, True)  # 扫描格变空
                            self.board[xPlus + 1] = (pieceValue + 1, False)  # 固定格
                            pieceValue = -1  # 间接重置固定格数值
                            change = True
                        lastValue = pieceValue  # 更新固定格数值
                        
                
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
        return [(row, column) for row in range(ROWS) for column in range(COLUMNS // 2) if self.board[column + row * COLUMNS][0] == 0] \
               if belong else \
                [(row, column) for row in range(ROWS) for column in range(COLUMNS // 2, COLUMNS) if self.board[column + row * COLUMNS][0] == 0]

    def getNext(self, belong, currentRound):
        """
        -> 根据随机序列得到在本方领域允许下棋的位置
        """
        available = [(row, column) for row in range(ROWS) for column in range(COLUMNS) \
                if ((column < COLUMNS // 2) == belong) and self.board[column + row * COLUMNS][0] == 0]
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
    
    # 塞进来的东西
    def oppoPosition(self, currentPlayer):  # 输入盘面, 判断最危险的对立
        oppoSet = set()
        if currentPlayer:
            xRange = range(3, 8)
            xRange2 = range(4, 8)
        else:
            xRange = range(5)
            xRange2 = range(4)
            
        for eightY in range(0, 32, 8):
            alarmX, alarmValue, alarmBelong = -1, -1, None
            for x in xRange:
                tempValue, tempBelong = self.board[eightY + x]
                if tempValue > 4:
                    if alarmValue == tempValue and alarmBelong != tempBelong:
                        for _ in range(alarmX + 1, x):
                            oppoSet.add((eightY // 8, _))
                if tempValue > 0:
                    alarmX, alarmValue, alarmBelong = x, tempValue, tempBelong
        for x in xRange2:
            alarmEightY, alarmValue, alarmBelong = -8, -1, None
            for eightY in range(0, 32, 8):
                tempValue, tempBelong = self.board[eightY + x]
                if tempValue > 4:
                    if alarmValue == tempValue and alarmBelong != tempBelong:
                        for _ in range(alarmEightY // 8 + 1, eightY // 8):
                            oppoSet.add((_, x))
                if tempValue > 0:
                    alarmEightY, alarmValue, alarmBelong = eightY, tempValue, tempBelong
        return list(oppoSet)

    def getPosList(self, isFirst, currentPlayer, currentRound):
        posList = self.oppoPosition(currentPlayer)
        if currentPlayer == isFirst and posList:
            return posList # 发现危险对立直接返回
        
        # 寻找可能较优的在对方棋盘落子的位点并加入搜索
        # TODO:优化向对方落子或防止对方向己方落子的策略，包括增加考虑的情况、优化算法效率、减少不必要的情况
        Nones = self.getNone(not currentPlayer)
        for (y, x) in Nones:
            # 寻找能堵塞对方移动的位点
            if (y - 1 < 0 or self.board[(y - 1) * COLUMNS + x][0] not in (0, 1)) \
                    and (y + 1 >= ROWS or self.board[(y + 1) * COLUMNS + x][0] not in (0, 1)) \
                    and (x - 1 < 0 or self.board[y * COLUMNS + (x - 1)][0] not in (0, 1)) \
                    and (x + 1 >= COLUMNS or self.board[y * COLUMNS + (x + 1)][0] not in (0, 1)):
                posList.append((y, x))
                continue
            
        Next = self.getNext(currentPlayer, currentRound)
        posList += [Next] if Next != () else []  # 己方落子位置

        lenNonself = len(Nones)
        if lenNonself:  # 当被迫落子，或者即将生成的子恰位于对立处，往对方落子的情况随机加一个
            if posList == []:
                posList.append(Nones[0])
            elif Next != ():
                up, down, left, right = (-1, None), (-1, None), (-1, None), (-1, None)
                for y in range(Next[0] - 1, -1, -1):
                    if self.board[y * COLUMNS + Next[1]][0]:
                        up = self.board[y * COLUMNS + Next[1]]
                        break
                for y in range(Next[0] + 1, ROWS):
                    if self.board[y * COLUMNS + Next[1]][0]:
                        down = self.board[y * COLUMNS + Next[1]]
                        break
                for x in range(Next[1] - 1, -1, -1):
                    if self.board[Next[0] * COLUMNS + x][0]:
                        left = self.board[Next[0] * COLUMNS + x]
                        break
                    elif self.board[Next[0] * COLUMNS + x][1] != currentPlayer:
                        break
                for x in range(Next[1] + 1, COLUMNS):
                    if self.board[Next[0] * COLUMNS + x][0]:
                        right = self.board[Next[0] * COLUMNS + x]
                        break
                    elif self.board[Next[0] * COLUMNS + x][1] != currentPlayer:
                        break
                if (up[0] != -1 and down[0] != -1 and up[0] == down[0] and up[1] != down[1]) \
                   or (left[0] != -1 and right[0] != -1 and left[0] == right[0] and left[1] != right[1]):
                    posList.append(Nones[0])
        return posList
    
    def evaluate(self, isFirst):
        """
        评估一个盘面的价值函数
        :param time:系统剩余思考时间，影响价值判断
        :return: 盘面的价值
        """
        value = 0
        for y in range(ROWS):
            for x in range(COLUMNS):
                chessValue, chessBelong = self.board[y * COLUMNS + x]
                if chessValue == 0:
                    continue
                isMyChess = (chessBelong == isFirst)
                inMySide = (x < 4) if isFirst else (x > 3)  # 棋子在我方
                inMyDeep = (x < 3) if isFirst else (x > 5)  # 棋子在我方后两列
                valuePlus = (1 if isMyChess else -1) * 2.5 ** chessValue
                # TODO：优化计算每个子价值的公式，可能考虑随时间、局数、盘面情况变化
                
                if inMySide ^ isMyChess:  # 当棋子入侵对方或我方被入侵时增大价值，增强进攻性
                    valuePlus *= 4
                if (not isMyChess) and inMyDeep:  # 当棋子处在我方内部时增大价值，增强防守性
                    valuePlus *= 2
                if chessValue >= 2 and \
                   ((y - 1 >= 0 and self.board[(y - 1) * COLUMNS + x] == (chessValue, chessBelong)) \
                   or (y + 1 < ROWS and self.board[(y + 1) * COLUMNS + x] == (chessValue, chessBelong)) \
                   or (x - 1 >= 0 and self.board[y * COLUMNS + (x - 1)] == (chessValue, chessBelong)) \
                   or (x + 1 < COLUMNS and self.board[y * COLUMNS + (x + 1)] == (chessValue, chessBelong))): # 相同子相邻加成，增强种田力
                    valuePlus *= 1.25
                
                # TODO:寻找更好的进攻策略的参数，可能考虑随时间、局数、盘面情况变化
                # TODO：寻找更好的合并策略，尤其在己方劣势时
                # TODO：寻找防止己方大子在中线围堵但不合并的方案
                value += valuePlus
        return value

# AI
class Player:
    class DecisionTreeNode:
        """
        决策树的节点类，存储有某个盘面以及与所有下一步可能情况的节点的链接
        """

        def __init__(self, board, depth, isFirst, parent=None):
            """
            初始化方法
            :param board: 节点存储的盘面
            :param depth: 节点的深度，初始盘面为0，每一个操作(一轮4个)深度增加1
            :param isFirst: AI是否为先手，全局稳定变量
            :param parent: 该节点的亲属节点
            """
            self.board = board
            self.depth = depth
            self.isFirst = isFirst
            # 分别从深度得到目前轮数、目前操作者和操作模式的信息
            self.currentRound = depth // 4
            self.currentPlayer = False if depth % 2 else True
            self.isCurrent = isFirst == self.currentPlayer  # 该节点下一步是否为AI执子
            self.mode = (depth % 4) // 2  # 该节点下一步操作类型，0为落子，1为移动
            self.parent = parent
            # TODO：目前版本没有使用到parent属性，若后续不需要则删去
            self.children = dict()  # 所有子节点，键为一个operation
            # operation数据结构规约：(x,y)表示在该位置落子，0-3中的整数表示向上、下、左、右移动
            self.value = 0  # 该节点对应最优路径尾的盘面价值，在search后更新
            self.bestOperation = None  # 该节点对应最优路径的下一步最优操作

        def search(self, maxDepth, time, abLimit=None):
            """
            从该节点向下搜索到maxDepth深，回溯得到每一步的最优操作
            具体而言，回溯时遇到己方执子的节点将价值设为子节点中的最大价值；遇到对方执子的节点将价值设为子节点中的最小价值
            将己方执子的层称为极大层（取最大值），对方执子的层称为极小层（取最小值）
            # TODO：增加可能的新的搜索模式
            :param maxDepth: 搜索到的最大深度，直到depth==maxDepth而不是搜索depth层
            :param time: 系统剩余思考时间，影响价值判断
            :param abLimit: ab剪枝限制参数，见后
            :return: None
            """
            if self.depth == maxDepth:  # 搜索到最大层数，计算价值并回溯
                self.value = self.board.evaluate(self.isFirst)
                return

            newAbLimit = None  # 初始化影响下一层AB剪枝的限制参数

            if self.mode == 0:  # 下一步为下棋
                for pos in self.board.getPosList(self.isFirst, self.currentPlayer, self.currentRound):  # 所有决定搜索的落子位置
                    if pos in self.children:  # 已经搜过，只需要更新价值而不需要重建节点
                        self.children[pos].search(maxDepth, time, newAbLimit)
                        newNode = self.children[pos]
                    else:
                        newBoard = self.board.copy()  # 用新棋盘模拟操作
                        newBoard.add(self.currentPlayer, pos)
                        newNode = Player.DecisionTreeNode(newBoard, self.depth + 1, self.isFirst, self)
                        newNode.search(maxDepth, time, newAbLimit)  # 新建节点并搜索
                        self.children[pos] = newNode

                    # alpha-beta剪枝模块，可以查阅网络上有关资料
                    # 具体而言，设节点a在极大层，其子节点b，c在极小层，b已经搜索完且价值为v_b
                    # 在搜索c的过程中，如果发现比v_b小的子节点，此时由于c在极小层必然会出现v_c<v_b
                    # 而a在极大层，所以v_c必然不会纳入考虑
                    # 这样，在此时便可以停止对c的搜索
                    # 在这里abLimit作为c的参数传入，代表着同层已搜索完节点的最大值（此处是v_b)
                    # 而newAbLimit在a层进行维护，在搜索子节点时传入，代表着下一层已搜索完节点的最大值
                    # 传入b时为None，说明还没有最大值产生；而搜完b时更新为v_b，将其传入c作为c的abLimit
                    # 反之同理
                    # 由于在比赛过程中每一次都使用原有的树向下延伸一层，可能被剪的枝在延展后会更优，所以重新搜索时仍然会重复考虑被剪的枝
                    # 实验表明这样做比每次重建树快

                    if newAbLimit is None:
                        newAbLimit = newNode.value
                        self.value = newAbLimit
                        self.bestOperation = pos
                    else:
                        # 极大层子节点中的最大值或极小层子节点中的最小值，同时维护newAbLimit和value
                        if (self.isCurrent and newNode.value > self.value) or (
                                not self.isCurrent and newNode.value < self.value):
                            self.value = newAbLimit = newNode.value
                            self.bestOperation = pos
                    # 极小层搜索到比abLimit的值小或极大层搜索到比abLimit的值大，停止对该节点的搜索，直接退回上一层
                    if abLimit is not None and ((self.isCurrent and newNode.value >= abLimit) or
                                                (not self.isCurrent and newNode.value <= abLimit)):
                        break
                    # TODO:增加新的剪枝策略

            else:  # 下一步为移动，ab剪枝策略同上
                for direction in ((3, 2, 1, 0) if self.currentPlayer else (2, 3, 0, 1)):
                    # 由于ab剪枝会在第二次遇到相同值时即不再搜索，因此会取第一个值
                    # 因此搜索顺序会影响策略，即启发式搜索
                    # TODO：研究启发式搜索的最佳顺序或增加新的启发式策略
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
            if not self.children:  # 无步可走，子节点只有None操作
                newBoard = self.board.copy()
                newNode = Player.DecisionTreeNode(newBoard, self.depth + 1, self.isFirst, self)
                newNode.search(maxDepth, time)
                self.children[None] = newNode
                self.value = newNode.value
                self.bestOperation = None

    class DecisionTree:
        """
        决策树，只负责存储根节点
        """
        def __init__(self, isFirst, array):
            """
            初始化方法
            :param isFirst: AI是否为先手，全局稳定变量
            :param array: 比赛开始生成的随机序列
            """
            nullBoard = MyChessboard(Chessboard(array))  # 用优化后的棋盘类生成的空棋盘
            self.maxDepth = 4 * len(array)  # 尾盘时搜索深度溢出
            self.root = Player.DecisionTreeNode(nullBoard, 0, isFirst)  # 存储当前盘面对应的节点

        def search(self, depth, time):
            """
            从根部开始搜索
            :param depth: 搜索层数，与节点search()方法的depth不同
            :param time: 系统剩余时间
            """
            self.root.search(min(self.root.depth + depth, self.maxDepth), time)

        def applyOperation(self, operation, currentBoard):
            """
            对方或己方进行一步操作后更改根节点
            :param operation:见上述规约
            :param currentBoard:当前盘面，用于新生成节点时初始化
            :return:
            """
            if operation in self.root.children:
                self.root = self.root.children[operation]
                self.root.parent = None
            else:  # 子节点中不存在该操作（一般为对方向己方落子），重新生成树
                self.root = Player.DecisionTreeNode(MyChessboard(currentBoard), self.root.depth + 1, self.root.isFirst)

        def getbestOperation(self):  # 获取当前下一步的最优策略
            return self.root.bestOperation
        
        def BFSTree(self):
            '''
            广度优先遍历树，返回字符串
            '''
            res = [(None, self.root, 0)]
            currentLevel = 0
            ret = ""
            old_parent = None
            while res:
                action, cur, level = res.pop(0)
                if level > currentLevel:
                    old_parent = cur.parent
                    currentLevel = level
                    ret += '\n'
                if old_parent != cur.parent:
                    old_parent = cur.parent
                    ret += '| '
                ret += '[' + str(action) + ', ' + str(cur.value // 0.01 / 100) + '] '
                for child in cur.children:
                    res.append((child, cur.children[child], currentLevel + 1))
            return ret + '\n'

    def __init__(self, isFirst, array):
        """
        初始化方法
        :param isFirst: AI是否为先手，全局稳定变量
        :param array: 比赛开始生成的随机序列
        """

        self.isFirst = isFirst
        self.array = array
        self.decisionTree = self.DecisionTree(self.isFirst, array)
        self.maxDepth = 6
        self.systemTime = 10
        self.decisionTree.search(self.maxDepth, self.systemTime)

    def output(self, currentRound, board, mode):
        """
        :param currentRound: 当前轮数, 为从0开始的int
        :param board: 当前棋盘
        :param mode: mode = 'position' 对应位置模式,mode = '_position' 对应位置模式但无法落子,mode = 'direction' 对应方向模式,mode = '_direction' 对应方向模式但无法落子
        :return:
        """
        # 时间控制模块
        if currentRound % 20 == 0:
            # TODO: 优化时间分配策略，最大化时间利用率和胜率
            self.maxDepth = 7
            
            # 防止超时
            # TODO：优化尾盘时间分配策略
            self.systemTime = board.getTime(self.isFirst)
            if self.systemTime < 0.50:
                self.maxDepth = 4
            if self.systemTime < 0.25:
                self.maxDepth = 2

        if currentRound == 0 and mode == 'position' and self.isFirst:
            pass
        else:
            # 更新对方操作
            lastOperation = board.getDecision(not self.isFirst)
            # 修改为operation的规约
            lastOperation = None if lastOperation == () else (
                lastOperation[0] if len(lastOperation) == 1 else lastOperation)
            self.decisionTree.applyOperation(lastOperation, board)  # 更新策略树

        if mode[0] == '_':
            # 不可操作时不搜索树
            # 第一公理：某一步若继续搜索不会改变当前步策略，则停止搜索
            self.decisionTree.applyOperation(None, board)
            return None
        # 搜索最优策略
        if self.decisionTree.getbestOperation() != None and mode == 'position':
            # position模式用上次搜索的结果
            pass
        else:
            self.decisionTree.search(self.maxDepth, self.systemTime)
        bestOperation = self.decisionTree.getbestOperation()  # 获取当前步操作并更新策略树
        self.decisionTree.applyOperation(bestOperation, board)
        return bestOperation


# 一些和棋盘与搜索树有关的测试模块
def test1(board):
    """
    测试棋盘移动操作的效率
    """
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
    """
    测试棋盘复制操作的效率
    """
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
    """
    测试棋盘返回价值列表的效率，只适用于旧棋盘
    """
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
    """
    测试策略树搜索的效率
    """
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
    num = int(input("输入随机数:"))
    array = [num for i in range(100)]
    
    print("输入盘面:")
    strb = input().split() + input().split() + input().split() + input().split()
    board = MyChessboard(Chessboard(array))
    for i in range(32):
        board.board[i] = (int(strb[i][1]) * 10 + int(strb[i][2]), (True if strb[i][0] == '+' else False))
    
    player = Player(True, array)
    player.decisionTree = player.DecisionTree(True, array)
    player.decisionTree.root.board = board
    player.decisionTree.search(int(input("输入搜索层数：")), 0)
    print(player.decisionTree.BFSTree())
    print('AI选择:', player.decisionTree.getbestOperation())
